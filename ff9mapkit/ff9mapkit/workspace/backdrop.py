"""The click-authoring backdrop — Rung 0 of ``studies/click-authoring/PLAN.md``.

:class:`BackdropCanvas` shows a field's background ART under its CAMERA and turns clicks into
exact world floor coordinates through the proven plane homography.

THE FRAME LAW (HOP 1 — widget px -> canvas px): the graphics SCENE is the logical painted
canvas — ``sceneRect = (0, 0, range.w, range.h)``, 384x448 for a single screen. The art
pixmap, whatever its file resolution (painted layers ship at 4x; the retired HTML tracer
displayed at 2x), is transformed to fill exactly that rect at ``set_backdrop`` time, and
display zoom lives in the view transform. So widget->canvas is ``viewportTransform`` and
NOTHING else — the three coordinate scales (logical / display / layer) never meet a call site.

HOP 2 (canvas px -> world) is :func:`ff9mapkit.imagefield.click_to_world`: the ONE
conversion, horizon-guarded (a click at/above the horizon REFUSES — ``click_refused`` — never
clamps to absurd depth) and self-checked (every accepted click re-projects through
``cam.to_canvas`` and must land back on the click: the inv3-not-transpose tripwire).

View grammar = the atlas family's (Ctrl+scroll zoom / Ctrl+0 fit / Ctrl+1 1:1, pan by drag);
a press-release pair that travels no further than the slop is a CLICK, so panning and
placement share the left button without a mode. The canvas is painted, so CALIBRE reaches it
via ``set_scale`` and themes via ``retheme`` (the mapview rule).

Rung 1 adds TRACE mode: the floor polygon authored directly on the art — click to append a
vertex (below the horizon only), drag a handle to move it, right-click to delete, with the
live +48u collision-outset preview derived through the same conversions. The canvas never
touches a document: a completed gesture ends in ONE ``on_floor(points)`` callback and the
host owns the write + undo (the StageCanvas contract). Vertices are kept in CANVAS px (the
authoring truth, exactly the HTML tracer's frame); world coordinates are derived per render,
so a pitch change re-judges every vertex against the new horizon (invalid ones mark red and
suspend the outset preview instead of silently mis-projecting).
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF, QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsEllipseItem, QGraphicsPolygonItem, QGraphicsScene, QGraphicsSimpleTextItem,
    QGraphicsView, QLabel,
)

from .. import imagefield
from ..editor.theme import _contrast as _hex_contrast, derive
from ..scene import cam as _cam
from . import icons
from .widgets import mark_grabbable

# A canvas label's state mark (_label's `mark=`): the alert shape that says "this has a problem" beside the
# words, never a warning GLYPH in them (U+26A0 paints as a colour emoji on Windows: icons.TextItemMark).
_LABEL_MARKS = {"warn": "alert-warn", "error": "alert-error"}


def warn_tip(tip, warn) -> str:
    """A zone's tooltip with its warning, if it has one, on a line of its own that SAYS it is one:
    ``"<tip>\\nWarning: <warn>"``. A tooltip is plain text and cannot hold the alert mark, so the word
    carries it (the zone's own label wears the mark: ``_label(mark=)``) -- never a warning glyph, which
    paints as a colour emoji on Windows (tests/test_gui_no_emoji.py)."""
    return f"{tip}\nWarning: {warn}" if warn else str(tip)


def _contrast(a: QColor, b: QColor) -> float:
    return _hex_contrast(a.name(), b.name())

_ZOOM_MIN, _ZOOM_MAX = 0.1, 8.0
_CLICK_SLOP_PX = 4          # press->release travel at/under this = a click, past it = a pan
_HANDLE_R = 4               # a trace vertex handle's screen radius at 100% (px, zoom-immune;
                            # every glyph dimension scales with the text-size dial: _k)
_LABEL_TIERS = 3            # how far a label may be pushed from home, in plate heights
_KEY_STEP = 8               # an arrow key moves the keyboard crosshair this many canvas px
                            # (Shift: one canvas px)


class BackdropCanvas(QGraphicsView):
    """A background pixmap + a camera; clicks become world floor points.

    Rung 0 is the primitive; Rung 1's trace mode authors the floor polygon on it. The canvas
    emits, it never writes — hosts own every document mutation."""

    floor_clicked = Signal(float, float)     # world (x, z) of an accepted left-click (plane mode)
    surface_clicked = Signal(object)         # a walkmesh hit dict (place mode; see _emit_surface)
    contact_clicked = Signal(float, float)   # CANVAS px of a click (contact mode; the host judges
                                             # it through occluder_z — ONE owner of both refusals)
    cutout_moved = Signal(int, float, float)   # a snip overlay drag ended: (index, new x, new y)
    contact_moved = Signal(int, float, float)  # a contact-handle drag ended: (index, cx, cy)
    region_drawn = Signal(object)            # rung 4: a 4-corner quad completed — [(x, z)] * 4
    region_changed = Signal(int, object)     # a region gesture ended: (index, its new [(x, z)] quad)
    region_deleted = Signal(int)             # the region menu's delete — the host owns the doc op
    region_retarget = Signal(int)            # "Set gateway target…" — the host asks + writes
    region_reword = Signal(int)              # "Set message…" (events) — the host asks + writes
    region_opened = Signal(int)              # "Edit in the Editor…" (surfaces) — the host shows its form
    region_clicked = Signal(int)             # select mode: a click on a zone -- the host shows its row
    marker_moved = Signal(int, object)       # place mode: a marker dragged — (index, walkmesh hit)
    marker_clicked = Signal(int)             # place/select mode: a press on a marker that did not travel
    marker_deleted = Signal(int)             # the marker menu's delete — the host owns the doc op
    marker_opened = Signal(int)              # the marker menu's "Open in the Editor" (``open``)
    # A region or marker menu runs its OWN event loop (QMenu.exec), and a host can be re-fed under
    # it (a Trace reload). Its answer is a bare index, so the host is told the menu is opening --
    # (kind "region"/"marker", index), before the loop -- and that it has closed (after the answer
    # was emitted, or none), to bind the answer to what was under it when it opened (audit :101).
    # Every host binds them through ONE judge, :class:`MenuAnswers` (below the canvas).
    menu_opening = Signal(str, int)
    menu_closed = Signal()
    click_refused = Signal(str)              # why a click (or a menu's answer) changed nothing

    def __init__(self, palette, *, scale=100, on_floor=None):
        super().__init__()
        self.pal = palette
        self._scale = scale if scale in range(50, 301) else 100
        self._cam = None
        self._pixmap = None
        self._zoom = 1.0
        self._fit_pending = False
        self._fit_zoom = None                # the zoom the last fit chose: while the view still
                                             # sits at it, a resize re-fits (a fitted view has no
                                             # scroll range, so there is no pan to lose)
        self._press_pos = None
        self._trace_mode = False
        self._trace = []                     # [(cx, cy)] canvas px — the authoring truth
        self._trace_items = []               # [{anchor, i}] rebuilt per render
        self._drag = None                    # live vertex drag, cleared by every _rebuild
        self.on_floor = on_floor             # ONE call per completed gesture (add/move/delete)
        self._place_mode = False             # Rung 3: clicks raycast the field's walkmesh
        self._select_mode = False            # the Editor's room: clicks PICK placed things (markers
                                             # drag as in place mode; the floor itself takes nothing)
        self._sel_markers = frozenset()      # what the host has selected: drawn with a focus ring
        self._sel_regions = frozenset()      # ...and a heavier outline (never by hue alone)
        self._contact_mode = False           # Rung 2: clicks are occluder ground contacts (canvas px)
        self._surface_tris = []              # RENDER-frame triangles (mesh_world_tris's output)
        self._surface_floors = []            # floor index per triangle (or empty)
        self._markers = []                   # [{pos: (x,y,z) render frame, label, kind}]
        self._marker_items = {}              # i -> the marker anchor (live drag target)
        self._cutouts = []                   # rung 2 previews: see set_cutouts
        self._cutout_items = {}              # i -> the overlay pixmap item (live drag target)
        self._contact_items = {}             # i -> the contact anchor item (live drag target)
        self._region_mode = False            # rung 4: clicks author trigger-region quads
        self._regions = []                   # the fed rows: see set_regions
        self._region_items = {}              # i -> the quad polygon item (live drag target)
        self._region_handle_items = {}       # (i, corner) -> the corner anchor (live drag target)
        self._region_edge_items = {}         # i -> the walk-out edge line (gateways)
        self._region_law_items = {}          # i -> [spill/gap overlay items] (hidden mid-drag)
        self._region_label_items = {}        # i -> the label anchor (follows a live drag)
        self._region_case_items = {}         # i -> the casings under its quad/edge (follow too)
        self._pending_region = []            # world (x, z) corners of the quad being drawn
        self._labels = []                    # on-art labels, for the de-collision pass (P21)
        self._glyphs = []                    # haloed glyphs: obstacles for that pass
        self._ink = derive(palette)
        self._kb_pt = None                   # the keyboard crosshair, CANVAS px (a document
                                             # point: the view follows it, never the reverse);
                                             # None until an arrow key first shows it (E7/E15)
        self._kb_item = None                 # its anchor in the current scene
        self._kb_hint = False                # the canvas took the keyboard from a key: the pill
                                             # names the keys
        self._kids = []                      # STRONG refs to child items (labels/dots/glyphs):
                                             # a parented QGraphicsItem whose only Python wrapper
                                             # dies can be GC-DELETED on the C++ side mid-handler
                                             # (shiboken ownership), leaving itemAt() wrappers
                                             # stale and the scene teardown double-freeing
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(palette["surface"]))
        self.setAccessibleName("Field backdrop")
        # its accessible description is set by _sync_hint: what a click does in THIS tool
        self._hint = QLabel("", self.viewport())   # the mode's own words: _sync_hint
        self._hint.setObjectName("backdropHint")   # selector-scoped (the round-9 census law)
        self._hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._coords = QLabel("", self.viewport())  # live world readout while a vertex drags
        self._coords.setObjectName("backdropHint")
        self._coords.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._coords.hide()
        # THE NOTE: the host doc's status line, pinned over the canvas's top-left instead of a row of
        # its own under it (the owner: the bottom note took height the canvas needed). Top-left, because
        # the bottom is where the near floor edge, doors and contacts live -- the hint pill yields that
        # corner after one click for the same reason. Click-through, wraps to a measure, and it sits on
        # an OPAQUE plate in an ink the theme fences at 4.5:1 on its surface (the P20 text rule): a
        # warning here is read over arbitrary art, so no glyph may touch the art.
        self.note = QLabel("", self.viewport())
        self.note.setObjectName("backdropNote")
        self.note.setWordWrap(True)
        self.note.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.note.hide()
        self._note_state = ""
        self._style_hint()
        self._sync_hint()

    def _sync_hint(self):
        """The pill says what a click does in THIS mode (P18), and is shown again: called on a
        mode change and a new field. The first click or drag hides it -- it covers the art's
        bottom-right, where the near floor edge, doors and contacts live."""
        self._hint.setText(self._hint_text())
        self._hint.show()
        self._place_hint()
        self.setAccessibleDescription(self._describe())

    def _describe(self):
        """What this canvas is and how to drive it in the tool it is in, for a screen reader:
        the pill's own first words, then the keys that answer here."""
        what = self._hint_text().split(" · ")[0]
        if self._cam is None:
            return ("The field's background art. It has no camera yet, so nothing here can be "
                    "clicked; Ctrl+0 fits it to the view.")
        more = ("" if self._contact_mode else
                "; Shift+F10 or the Menu key opens the menu of what is under it, and Delete "
                "deletes that thing")
        return (f"The field's background art under its camera: {what}. The dashed line is the "
                f"camera's horizon, above which no floor exists. From the keyboard, the arrow "
                f"keys aim a crosshair (Shift moves it one pixel) and Enter or Space clicks "
                f"there{more}.")

    def _hint_text(self):
        if self._cam is None:
            return "Ctrl+scroll zooms · Ctrl+0 fits"   # nothing on this canvas resolves a click
        if self._region_mode:
            what = "click 4 corners"               # (Esc: the tool's tooltip -- this pill hides on
            #                                        the first corner, before Esc can do anything)
        elif self._select_mode:
            what = "click a thing to edit it · drag to move it"
        elif self._contact_mode:
            what = "click the object's base"
        elif self._trace_mode:
            what = "click the floor's outline"
        else:
            what = "click the floor"
        if not self._kb_hint:                      # the keys: only for a canvas reached from
            return f"{what} · Ctrl+scroll zooms"   # the keyboard
        # nothing in the Cut-outs tool has a menu or a Delete: do not promise them there
        more = "" if self._contact_mode else " · Shift+F10 menu · Delete deletes"
        return f"{what} · Ctrl+0 fits\narrows aim · Enter clicks{more}"

    # -- text + geometry (CALIBRE) --
    def _font(self, pt, bold=False):
        weight = QFont.Weight.DemiBold if bold else QFont.Weight.Normal
        return QFont("Segoe UI", max(1, round(pt * self._scale / 100)), weight)

    def _k(self, v):
        """A glyph dimension at the text-size dial (V15): handles, glyphs, halos and label
        offsets grow with the labels beside them, and a press resolves by the item's own shape,
        so the hit area grows with them."""
        return v * self._scale / 100

    def set_scale(self, pct):
        pct = pct if pct in range(50, 301) else 100
        if pct == self._scale:
            return
        self._scale = pct
        self._style_hint()
        self._rebuild()

    def retheme(self, palette):
        self.pal = palette
        self.setBackgroundBrush(QColor(palette["surface"]))
        self._style_hint()
        self._rebuild()

    def _style_hint(self):
        surf = QColor(self.pal["surface"])
        sheet = ("QLabel#backdropHint {"
                 f"color: {self.pal['muted']};"
                 f"background: rgba({surf.red()},{surf.green()},{surf.blue()},0.86);"
                 "border-radius: 9px; padding: 2px 9px; }")
        for lab in (self._hint, self._coords):
            lab.setFont(self._font(8))
            lab.setStyleSheet(sheet)
        self._coords.setStyleSheet(sheet.replace(self.pal["muted"], self.pal["text"], 1))
        ink = {"warn": "warn_text", "error": "error_text"}.get(self._note_state, "muted")
        self.note.setFont(self._font(9))
        self.note.setStyleSheet(
            "QLabel#backdropNote {"
            f"color: {self._ink.get(ink, self.pal['muted'])};"
            f"background: {self.pal['surface']};"           # opaque: the art never touches a glyph
            f"border: 1px solid {self.pal['border']};"
            "border-radius: 9px; padding: 3px 10px; }")
        self._place_hint()

    def _child(self, item, parent):
        """Adopt a SCENE-CREATED item as ``parent``'s child. THE GC-CHILD LAW: an item
        constructed with a parent argument is PYTHON-owned to shiboken, so its wrapper's GC
        deletes the C++ child under a live scene (stale itemAt hits mid-handler) and its
        finalizer double-frees after a scene.clear() (an exit access violation). Creating via
        ``scene.addX`` then ``setParentItem`` keeps ownership C++-side both ways; ``_kids``
        keeps the wrapper alive as a belt. Data slots 2/3 carry the anchor's own tag so
        press resolution reads the hit alone — never a parentItem() walk, the poison call
        (studies/pyside-gc-crash)."""
        item.setParentItem(parent)
        item.setData(2, parent.data(0))            # the anchor's tag, resolvable in place
        item.setData(3, parent.data(1))
        self._kids.append(item)
        return item

    # -- ON-ART furniture: the art is an ARBITRARY ground (P20) --
    # A hand-painted background spans every luminance, so no single UI token survives on it
    # (accent on the tan fixture floor measured 1.11-1.83:1). Three rules, each one ground the
    # furniture brings with it instead of borrowing the art:
    #   TEXT sits on an opaque surface PLATE in an ink the theme already fences at 4.5:1 on its
    #     surface (text / warn_text / error_text) -- the art never touches a glyph.
    #   HANDLES + GLYPHS wear a two-tone halo, a white ring inside a black one: whatever the art,
    #     one of the pair clears 4.5:1 against it (black/white straddle every luminance).
    #   LINES ride a casing in black or white, whichever is further from the stroke; every
    #     stroke token clears 3:1 against its own casing, the colour it is always adjacent to.
    def _casing(self, color):
        c = QColor(color)
        return QColor(0, 0, 0) if _contrast(c, QColor(0, 0, 0)) >= _contrast(c, QColor(255, 255, 255)) \
            else QColor(255, 255, 255)

    def _cased_pen(self, color, width, dash=None):
        """The (casing, stroke) pens of a cased line: the casing a solid 2 px wider underlay."""
        stroke = QPen(QColor(color), width)
        stroke.setCosmetic(True)
        if dash:
            stroke.setDashPattern(dash)
        case = QPen(self._casing(color), width + 2.0)
        case.setCosmetic(True)
        return case, stroke

    def _halo(self, anchor, path, grab=False, hollow=False):
        """The black outer ring under a handle/glyph (added BEFORE it, so it paints below);
        the glyph's own pen is the white inner ring. A tagged child, so a press on the rim
        resolves like a press on the glyph."""
        k = QColor(0, 0, 0)
        pen = QPen(k, self._k(4.4))
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        under = self._child(self._scene.addPath(
            path, pen, QBrush(Qt.BrushStyle.NoBrush) if hollow else QBrush(k)), anchor)
        self._glyphs.append((anchor, path.boundingRect().adjusted(-self._k(2.2), -self._k(2.2),
                                                                  self._k(2.2), self._k(2.2))))
        if grab:
            mark_grabbable(under)
        return under

    def _selection_ring(self, anchor):
        """The SELECTED marker's mark: a ring well outside the glyph, in the focus token (the 3:1
        non-text rung) on a black-or-white casing -- the on-art line rule (P20), so it reads on any
        art -- and larger than every unselected marker, so it is never hue alone."""
        ring = QPainterPath()
        ring.addEllipse(QPointF(0, 0), self._k(11), self._k(11))
        case, pen = self._cased_pen(QColor(self._ink["focus"]), self._k(2.4))
        no = QBrush(Qt.BrushStyle.NoBrush)
        self._child(self._scene.addPath(ring, case, no), anchor)
        self._child(self._scene.addPath(ring, pen, no), anchor)

    def _ring_pen(self):
        return QPen(QColor(255, 255, 255), self._k(1.4))

    def _label(self, anchor, text, ink, dx=6, dy=None, tip=None, mark=None):
        """On-art text: an opaque surface plate + an ink fenced on that surface, both children
        of ``anchor`` (zoom-immune), registered for the de-collision pass (P21). By default the
        plate sits up-right of the anchor with its bottom clear of the anchor's own glyph.
        ``tip``: the tooltip of the thing it names, for a label that may sit outside it.
        ``mark``: "warn" / "error" sets the alert mark before the words, on the same plate, in the
        label's own ink (icons.mark_text_item) -- THE way a canvas label says it has a problem;
        never a warning glyph in ``text``."""
        sc = self._scene
        anchor.setZValue(1)                        # over every leg / outline / ring: a line
                                                   # drawn later must not strike the text out
        plate = self._child(sc.addPath(QPainterPath(), QPen(Qt.PenStyle.NoPen),
                                       QBrush(QColor(self.pal["surface"]))), anchor)
        t = self._child(sc.addSimpleText(str(text)), anchor)
        for it in (plate, t):                      # a label is NOT its anchor's grab handle: it
            if anchor.data(0) != "regionlabel":    # can sit tiers away, and a press there would
                it.setData(2, None)                # snap the vertex to the cursor (P21, after
                it.setData(3, None)                # review); a click on it is a floor click. A
            if tip:                                # ZONE label keeps its tag: no press resolves
                it.setToolTip(tip)                 # it, only the right-click menu does -- and the
                                                   # warning it carries says "right-click it"
        t.setFont(self._font(8))
        t.setBrush(QBrush(QColor(ink)))
        lead = 0.0                                 # the mark's room: the words move right by it
        br = t.boundingRect()
        th = br.height()
        if mark:
            m = icons.mark_text_item(t, _LABEL_MARKS[mark])
            self._kids.append(m)                   # the wrapper's belt (as _child's)
            m.setData(2, t.data(2))                # a press on the mark resolves as one on the
            m.setData(3, t.data(3))                # words (the tags, never a parentItem() walk)
            if tip:
                m.setToolTip(tip)
            lead = m.room()
            # the plate holds the MARK too: an empty label's text box is empty (0 tall), and a warned zone
            # with no name drew its mark off a 2px plate, straight on the art
            th = max(th, m.boundingRect().bottom())
        w, h = br.width() + 6 + lead, th + 2
        dx = self._k(dx)                           # offsets in glyph units (the dial, V15)
        if dy is None:
            dy = -h - self._k(8)                   # plate bottom at -9: clear of a r<=8 glyph
        else:
            dy = self._k(dy)
        rr = QPainterPath()
        rr.addRoundedRect(QRectF(0, 0, w, h), 3, 3)
        plate.setPath(rr)
        lab = {"anchor": anchor, "plate": plate, "text": t, "dx": dx, "dy": dy, "w": w, "h": h,
               "lead": lead}
        self._labels.append(lab)
        self._set_label_pos(lab, dx, dy)
        return t

    @staticmethod
    def _set_label_pos(lab, dx, dy):
        lab["plate"].setPos(dx - 3, dy - 1)
        lab["text"].setPos(dx + lab.get("lead", 0.0), dy)   # its mark (a child) sits in the lead

    def _decollide_labels(self):
        """Shuffle overlapping labels to free vertical tiers (behaviordoc.StageCanvas's pass,
        in plate units). Labels live in SCREEN px, so what collides depends on the transform:
        re-run after every rebuild, fit, zoom and resize. Anchors never move -- only each
        label's offset does, so the leader point stays honest."""
        vw, vh = self.viewport().width(), self.viewport().height()
        placed = []                                # every glyph is an obstacle: a label must
        for a, box in self._glyphs:                # never hide a handle it happens to cross
            try:
                placed.append(box.translated(self.mapFromScene(a.pos()).toPointF()))
            except RuntimeError:
                return
        for lab in self._labels:
            try:
                base = self.mapFromScene(lab["anchor"].pos())
            except RuntimeError:                   # scene rebuilt under a stale list
                return
            w, h, step = lab["w"], lab["h"], lab["h"] + 1
            dx = lab["dx"]
            mirrored = vw > 40 and base.x() + dx + w > vw - 2
            if mirrored:
                dx = -dx - w                       # off the right edge: mirror to the left
            # At most _LABEL_TIERS tiers either way: a label pushed further than that stops
            # reading as its anchor's (no leader line says whose it is), so past the cap it
            # overprints near home instead. Never off the viewport: a clipped label is LOST,
            # an overprinted one is still there (P21, after review).
            # The OTHER side of its own glyph comes before any tier: a label lifted off a
            # neighbour's glyph landed beside that neighbour, and read as its name.
            cands = [(dx, lab["dy"])]
            if not mirrored and base.x() - lab["dx"] - w - 3 >= 1:
                cands.append((-lab["dx"] - w, lab["dy"]))
            cands += [(dx, lab["dy"] - step * k) for k in range(1, _LABEL_TIERS + 1)]
            cands += [(dx, lab["dy"] + step * k) for k in range(1, _LABEL_TIERS + 1)
                      if lab["dy"] + step * k >= self._k(8)]   # a DOWN tier clears the anchor's own glyph

            def rect(c):
                return QRectF(base.x() + c[0] - 3, base.y() + c[1] - 1, w, h)

            def onscreen(c):
                r = rect(c)
                return r.top() >= 1 and (vh <= 40 or r.bottom() <= vh - 1)

            visible = [c for c in cands if onscreen(c)] or cands[:1]
            pick = next((c for c in visible if not any(rect(c).intersects(p) for p in placed)),
                        visible[0])
            self._set_label_pos(lab, *pick)
            placed.append(rect(pick))

    def set_note(self, text, state=""):
        """Show the host doc's status line on the canvas (empty hides it). ``state`` is the
        widgets.set_state tier ("", "warn", "error") and picks the ink."""
        self._note_state = state or ""
        self.note.setText(text or "")
        self.note.setVisible(bool(text))
        self._style_hint()

    def _place_note(self):
        """The note's measure: a readable column, never wider than the view leaves -- its height then
        follows from the wrap, read off the label itself."""
        vp = self.viewport()
        self.note.ensurePolished()
        room = max(80, vp.width() - 20)
        want = self.note.fontMetrics().averageCharWidth() * 72 + 26   # a readable measure: ~72 chars
        # The ONE-LINE width, measured by Qt itself (font, QSS padding and border included): a
        # word-wrapped QLabel's sizeHint guesses a narrow column, and hand arithmetic over the
        # metrics wrapped one-liners in two (snap-caught). So ask with the wrap off, then restore it.
        self.note.setWordWrap(False)
        natural = self.note.sizeHint().width() + 2
        self.note.setWordWrap(True)
        w = min(room, want, natural)
        self.note.resize(w, self.note.heightForWidth(w))
        self.note.move(10, 8)

    def _place_hint(self):
        self._place_note()
        vp = self.viewport()
        self._hint.ensurePolished()
        full = self._hint_text()
        self._hint.setText(full)
        self._hint.adjustSize()                    # measure AFTER polish -- construction adjustSize lies
        room = max(80, vp.width() - 20)
        if self._hint.width() > room:              # a narrow view (the Editor's room beside its form) cut
            fm = self._hint.fontMetrics()          # the pill off at the LEFT -- its first words, the
            lines = full.split("\n")               # ones that matter. Elide the TAIL instead, on its own
            chrome = self._hint.width() - max(fm.horizontalAdvance(t) for t in lines)   # line(s): a
            avail = max(20, room - chrome)         # wrapped pill grew over the near floor, where doors live
            self._hint.setText("\n".join(fm.elidedText(t, Qt.TextElideMode.ElideRight, avail)
                                         for t in lines))
            self._hint.adjustSize()
        self._hint.move(vp.width() - self._hint.width() - 10,
                        vp.height() - self._hint.height() - 8)
        self._coords.adjustSize()
        self._coords.move(10, vp.height() - self._coords.height() - 8)

    # -- public: content --
    def set_backdrop(self, pixmap, cam, *, refit=True):
        """Feed the surface its two inputs (either may be None: art-only preview, or a bare
        camera frame). ``refit`` on a FIELD change only — a same-field re-render keeps the
        user's zoom/pan (the map's own contract)."""
        self._pixmap = pixmap
        self._cam = cam
        if refit:
            self.resetTransform()
            self._zoom = 1.0
            self._fit_pending = True
            self._kb_pt = None                     # a new frame: the crosshair starts over
            self._sync_hint()                      # a new field: the pill teaches again
        self._rebuild()

    def camera(self):
        return self._cam

    # -- public: Rung 1 trace mode --
    def set_trace_mode(self, on):
        on = bool(on)
        if on == self._trace_mode:
            return
        self._trace_mode = on
        if on:
            self._place_mode = False           # one click semantics at a time
            self._contact_mode = False
            self._region_mode = False
            self._select_mode = False
        self._sync_hint()
        self._rebuild()

    # -- public: Rung 3 place mode --
    def set_place_mode(self, on):
        """Clicks raycast the loaded walkmesh (``set_surface``) instead of the y=0 plane.
        Exclusive with the other modes — one click semantics at a time."""
        on = bool(on)
        if on == self._place_mode:
            return
        self._place_mode = on
        if on:
            self._trace_mode = False
            self._contact_mode = False
            self._region_mode = False
            self._select_mode = False
        self._sync_hint()
        self._rebuild()

    # -- public: Rung 2 contact mode --
    def set_contact_mode(self, on):
        """Clicks are occluder GROUND CONTACTS: a slop click emits ``contact_clicked`` with the
        raw CANVAS pixel and nothing else — the host judges it through ``imagefield.occluder_z``
        (the one owner of BOTH refusals: above-horizon and z >= Z_BASE 'trace the base, not the
        body'). Exclusive with trace/place for CLICKS; the traced polygon keeps RENDERING for
        context, but its handles go inert (no drag, no append, no delete)."""
        on = bool(on)
        if on == self._contact_mode:
            return
        self._contact_mode = on
        if on:
            self._trace_mode = False
            self._place_mode = False
            self._region_mode = False
            self._select_mode = False
        self._sync_hint()
        self._rebuild()

    # -- public: Rung 4 region mode --
    def set_region_mode(self, on):
        """Clicks author TRIGGER-REGION quads: four accepted clicks build one region
        (``region_drawn``), a corner or whole-quad drag re-shapes an existing one
        (``region_changed``), right-click offers rotate-the-walk-out-edge / delete. Exclusive
        with the other click semantics; the fed regions keep RENDERING in place mode for
        context (doc truth, like markers), but only region mode makes them grabbable."""
        on = bool(on)
        if on == self._region_mode:
            return
        self._region_mode = on
        self._pending_region = []
        if on:
            self._trace_mode = False
            self._place_mode = False
            self._contact_mode = False
            self._select_mode = False
        self._sync_hint()
        self._rebuild()

    # -- public: the Editor's room -- select mode --
    def set_select_mode(self, on):
        """Clicks PICK what is already placed: a marker drags and clicks exactly as in place mode
        (``marker_moved`` / ``marker_clicked``), a click on a zone emits ``region_clicked``, and a
        click on the bare floor does nothing at all -- in the Editor the room is how you choose a
        row, and a stray click there must never add one. Exclusive with the other modes."""
        on = bool(on)
        if on == self._select_mode:
            return
        self._select_mode = on
        if on:
            self._trace_mode = False
            self._place_mode = False
            self._contact_mode = False
            self._region_mode = False
            self._pending_region = []
        self._sync_hint()
        self._rebuild()

    def set_selection(self, markers=(), regions=()):
        """What the host has selected, by index in the last ``set_markers`` / ``set_regions`` feed:
        a selected marker wears a focus ring a size larger than itself, a selected zone a heavier
        outline -- the selection never rests on hue alone (the room sketch's rule). The host
        re-sends it after every feed; the indices are that feed's."""
        markers, regions = frozenset(markers or ()), frozenset(regions or ())
        if (markers, regions) == (self._sel_markers, self._sel_regions):
            return
        self._sel_markers, self._sel_regions = markers, regions
        self._rebuild()

    def selection(self) -> tuple:
        return self._sel_markers, self._sel_regions

    def set_regions(self, rows):
        """Feed the trigger regions: ``[{"i", "quad" ([(x, z)] * 4, world), "label", "kind"
        ("gateway"|"event"), "warn" (str|None)}]``. The canvas derives each row's engine-fan
        audit (:func:`ff9mapkit.imagefield.zone_fan_audit`) per render and PAINTS the
        disagreement — a dead zone hatches in error, an over-trigger spill washes in warn —
        so the law is visible, not just accepted. Corners project at the walkmesh's height
        when a surface is loaded (zone corners may hang OFF the mesh — that is normal donor
        layout), on the y=0 plane otherwise.

        A ``"surface"`` row (a ``[[surface]]`` walkmesh-attribute row) is no trigger: its
        ``quad`` is any 3+ point outline, or None for a row held to a floor alone, and its
        ``picked`` (render-frame triangles -- what the build marks, judged by the host through
        ``build.surface_picks``) paint as a fill. No fan audit (the build tests triangle
        CENTRES, not IsInQuad) and no walk-out edge; drawn dotted."""
        self._regions = list(rows or [])
        self._rebuild()

    def set_surface(self, tris, floors=None):
        """Feed the field's walkmesh in the RENDER frame (``imagefield.mesh_world_tris``'s
        output — the y-flip already applied there, never here). Drawn as the live walkable
        footprint; place-mode clicks intersect exactly these triangles."""
        self._surface_tris = list(tris or [])
        self._surface_floors = list(floors or [])
        self._rebuild()

    def set_markers(self, markers):
        """Placed-content markers: ``[{"pos": (x, y, z) render frame, "label": str}, ...]``.
        Screen-fixed furniture at each point's projected pixel; points behind the camera are
        skipped (they are not on this canvas). In place mode a marker is a grab handle: a drag
        emits ``marker_moved``, a press that does not travel ``marker_clicked`` (never a second
        placement on top of it), its menu ``marker_deleted`` -- each by its index in this list.
        ``locked`` (the host's reason it refuses every gesture): no grab cursor, no drag, no menu;
        the tooltip gives the reason and a click still only emits ``marker_clicked``. ``keep``:
        movable but never deleted -- no Delete. ``open``: the host can show its row in the Editor,
        so an unlocked marker's menu offers that (``marker_opened``)."""
        self._markers = list(markers or [])
        self._rebuild()

    def set_cutouts(self, cutouts):
        """Rung 2's foreground previews: ``[{"i", "pixmap" (QPixmap|None), "rect" ((x, y, w, h)
        canvas px | None = fill the frame), "contact" ((cx, cy)), "label", "bad", "locked"}]``.
        A full-frame cut-out (rect None) renders registered and inert; a SNIP renders at its
        rect and DRAGS (alpha-masked hits, so clicks through its transparent sky still trace) —
        one ``cutout_moved`` per completed drag. Every cut-out gets a draggable contact handle
        (``contact_moved``) — the depth anchor is authored geometry, exactly like a vertex."""
        self._cutouts = list(cutouts or [])
        self._rebuild()

    def set_floor(self, pts):
        """Feed the trace polygon (canvas px) WITHOUT firing ``on_floor`` — the host's own
        writes route here (load, undo/redo); user gestures route through ``_commit_floor``."""
        self._trace = [tuple(p) for p in (pts or [])]
        self._rebuild()

    def floor(self):
        return list(self._trace)

    # -- public: THE two conversions --
    def click_to_world(self, pt) -> tuple:
        """Widget/viewport point -> world floor (x, z). HOP 1 is the view transform alone;
        HOP 2 is the imagefield conversion (horizon guard + round-trip self-check). Raises
        :class:`ff9mapkit.imagefield.ImageFieldError` when there is no floor under the click."""
        if self._cam is None:
            raise imagefield.ImageFieldError("this backdrop has no camera — clicks cannot "
                                             "resolve to world coordinates")
        c = self._widget_to_canvas(pt)
        return imagefield.click_to_world(self._cam, (c.x(), c.y()))

    def world_to_click(self, p) -> QPointF:
        """World floor (x, z) -> the widget/viewport point it appears under (the inverse
        hop pair, same two laws)."""
        if self._cam is None:
            raise imagefield.ImageFieldError("this backdrop has no camera — world points "
                                             "cannot resolve to widget coordinates")
        cx, cy = imagefield.world_to_click(self._cam, (p[0], p[1]))
        return self.viewportTransform().map(QPointF(cx, cy))

    def _widget_to_canvas(self, pt) -> QPointF:
        """HOP 1, the ONLY widget->canvas conversion: the view transform, float-exact
        (``mapToScene`` would quantize to integer px first)."""
        inv, _ = self.viewportTransform().inverted()
        return inv.map(QPointF(pt))

    # -- the canvas frame --
    def _frame_wh(self):
        if self._cam is not None and self._cam.range and self._cam.range[0]:
            return int(self._cam.range[0]), int(self._cam.range[1])
        if self._pixmap is not None and not self._pixmap.isNull():
            return self._pixmap.width(), self._pixmap.height()
        return imagefield.CANVAS_W, imagefield.CANVAS_H

    def _rebuild(self):
        sc, pal = self._scene, self.pal
        self._drag = None                          # scene.clear() deletes any grabbed item
        self._trace_items = []
        self._cutout_items = {}
        self._contact_items = {}
        self._marker_items = {}
        self._region_items = {}
        self._region_handle_items = {}
        self._region_edge_items = {}
        self._region_law_items = {}
        self._region_label_items = {}
        self._region_case_items = {}               # i -> [quad casing, edge casing?]
        self._kids = []                            # the old scene's children die WITH the clear
        self._labels = []                          # every _label call, for the de-collision pass
        self._glyphs = []                          # (anchor, screen box) of every haloed glyph
        self._ink = derive(pal)                    # the *_text inks fenced on the plate's surface
        self._kb_item = None
        self._coords.hide()
        sc.clear()
        w, h = self._frame_wh()
        sc.setSceneRect(QRectF(0, 0, w, h))
        if self._pixmap is not None and not self._pixmap.isNull():
            item = sc.addPixmap(self._pixmap)      # whatever its resolution, it FILLS the frame
            item.setTransform(QTransform.fromScale(w / self._pixmap.width(),
                                                   h / self._pixmap.height()))
            item.setData(0, "backdrop")
        self._draw_cutout_overlays(w, h)           # art layers, under every instrument
        border = QPen(QColor(pal["border"]), 1.0)
        border.setCosmetic(True)
        frame = sc.addRect(QRectF(0, 0, w, h), border)
        frame.setData(0, "frame")
        self._draw_surface()
        self._draw_regions()
        self._draw_pending_region()                # renders on a bare canvas too (first quad)
        self._draw_horizon(w, h)
        self._draw_trace()
        self._draw_cutout_handles()                # grab furniture TOPMOST (the behaviordoc law)
        self._draw_region_handles()
        self._draw_markers()
        self._decollide_labels()
        self._draw_kb_cross()                      # topmost: it is where the next key acts

    def _draw_kb_cross(self):
        """The keyboard crosshair: four arms around an open centre (the aimed pixel stays
        visible), a white stroke on a black one so it holds on any art (the handles' halo).
        Inert to the mouse; shown only while the canvas has the keyboard."""
        self._kb_item = None
        if self._kb_pt is None:
            return
        sc = self._scene
        a = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
        a.setPos(*self._kb_pt)
        a.setFlag(a.GraphicsItemFlag.ItemIgnoresTransformations)
        a.setData(0, "kbcross")
        a.setZValue(3)
        path = QPainterPath()
        for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            path.moveTo(self._k(3) * sx, self._k(3) * sy)
            path.lineTo(self._k(10) * sx, self._k(10) * sy)
        for color, width in ((QColor(0, 0, 0), 4.4), (QColor(255, 255, 255), 1.6)):
            pen = QPen(color, self._k(width))
            pen.setCapStyle(Qt.PenCapStyle.SquareCap)
            arm = self._child(sc.addPath(path, pen), a)
            arm.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        a.setVisible(self.hasFocus())
        self._kb_item = a

    def _draw_horizon(self, w, h):
        """The refusal boundary, visible: a dashed line at ``horizon_canvas_y`` with a
        screen-fixed label. A horizon ABOVE the frame (every canvas row is floor) is marked on
        the top edge with how far off it is -- the default Trace pitch puts it 4 px up, and the
        tooltip that says to line it up had nothing to point at (finding T27). Only for a host
        that sets ``mark_horizon_off_frame`` (Trace, where the author lines the horizon up; on a
        field's own camera in Place it is not an instrument). Below the frame, none is floor:
        nothing drawn (the guard still refuses either way)."""
        if self._cam is None:
            return
        hy = _cam.horizon_canvas_y(self._cam)
        if hy < 0 and getattr(self, "mark_horizon_off_frame", False):
            case, pen = self._cased_pen(self.pal["warn"], 1.6, [2, 4])
            self._scene.addLine(0, 0, w, 0, case).setData(0, "casing")
            self._scene.addLine(0, 0, w, 0, pen).setData(0, "horizonedge")
            anchor = self._scene.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
            anchor.setPos(6, 0)
            anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
            anchor.setData(0, "horizonedgelabel")
            # short: the plate sits ON the art's top strip, where the eye level is matched (at
            # 150% the long form spanned the whole photo and ran off its right edge -- review)
            self._label(anchor, f"↑ horizon {max(1, round(-hy))} px",
                        self._ink["warn_text"], dx=0, dy=2)
            return
        if not 0 <= hy < h:
            return
        case, pen = self._cased_pen(self.pal["warn"], 1.6, [6, 4])   # cosmetic: survives fit zoom
        self._scene.addLine(0, hy, w, hy, case).setData(0, "casing")
        line = self._scene.addLine(0, hy, w, hy, pen)
        line.setData(0, "horizon")
        anchor = self._scene.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
        anchor.setPos(6, hy)
        anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
        anchor.setData(0, "horizonlabel")
        self._label(anchor, "horizon — no floor above", self._ink["warn_text"], dx=3)

    # -- Rung 3: the walkable footprint + placed-content markers --
    def _draw_surface(self):
        """The walkmesh as a live footprint (the compose_background idiom, vector form):
        translucent fills + cosmetic outlines, one item per triangle. Behind-camera triangles
        are simply not on this canvas."""
        if not self._surface_tris or self._cam is None:
            return
        acc = QColor(self.pal["accent"])
        fill = QColor(acc)
        fill.setAlpha(26)
        case, pen = self._cased_pen(acc, 1.0)
        polys = []
        for a, b, c in self._surface_tris:
            try:
                pts = [imagefield.world_point_to_click(self._cam, p) for p in (a, b, c)]
            except imagefield.ImageFieldError:
                continue
            polys.append(QPolygonF([QPointF(x, y) for x, y in pts]))
        for poly in polys:                         # every casing first: a casing must never
            self._scene.addPolygon(poly, case).setData(0, "casing")   # cut a neighbour's edge
        for poly in polys:
            it = self._scene.addPolygon(poly, pen, QBrush(fill))
            it.setData(0, "meshtri")

    def _marker_path(self, kind):
        """Placed content speaks its KIND by shape (P25), not only through its label: npc a
        circle, prop a square, chest a lidded box, spawn a triangle, arrival a diamond, a
        ``[[marker]]`` (a named floor point a cutscene walks to) a plus -- the Map view's cross."""
        p = QPainterPath()
        if kind == "marker":
            a, w = 6.0, 1.8                        # arm reach, half the arm's thickness
            p.addPolygon(QPolygonF([QPointF(x, y) for x, y in (
                (-w, -a), (w, -a), (w, -w), (a, -w), (a, w), (w, w), (w, a), (-w, a),
                (-w, w), (-a, w), (-a, -w), (-w, -w))]))
            p.closeSubpath()
        elif kind == "prop":
            p.addRect(QRectF(-4.5, -4.5, 9, 9))
        elif kind == "chest":
            p.addRect(QRectF(-6, -4, 12, 8))
            p.moveTo(-6, -1)
            p.lineTo(6, -1)                        # the lid seam
        elif kind == "spawn":
            p.addPolygon(QPolygonF([QPointF(0, -6), QPointF(5.5, 4), QPointF(-5.5, 4)]))
            p.closeSubpath()
        elif kind == "arrival":
            p.addPolygon(QPolygonF([QPointF(0, -6), QPointF(6, 0), QPointF(0, 6),
                                    QPointF(-6, 0)]))
            p.closeSubpath()
        else:                                      # npc and anything unknown
            p.addEllipse(QPointF(0, 0), 5, 5)
        return QTransform.fromScale(self._k(1), self._k(1)).map(p)   # at the dial (V15)

    def _draw_markers(self):
        if not self._markers or self._cam is None:
            return
        color = QColor(self.pal["text"])
        grab = self._place_mode or self._select_mode   # the Place tool's handles (P16) and the
        #                                            Editor room's picks: inert
        for i, m in enumerate(self._markers):      # under Regions corners and on the Trace tab
            try:
                cx, cy = imagefield.world_point_to_click(self._cam, m["pos"])
            except imagefield.ImageFieldError:
                continue                       # behind the camera: not on this canvas
            anchor = self._scene.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
            anchor.setPos(cx, cy)
            anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
            anchor.setData(0, "marker")
            anchor.setData(1, i)
            path = self._marker_path(m.get("kind"))
            free = grab and not m.get("locked")    # the host refuses every gesture on a locked one
            if i in self._sel_markers:             # the selection: a cased focus ring a size up,
                self._selection_ring(anchor)       # under the glyph (a press on it is a press on it)
            halo = self._halo(anchor, path, free)
            # a marker the host will never move LOOKS fixed in a still image too: the muted ink
            # (never hollow -- hollow means INVALID on this canvas, and this marker is fine)
            ink = QColor(self.pal["muted"]) if grab and not free else color
            gl = self._child(self._scene.addPath(path, self._ring_pen(), QBrush(ink)), anchor)
            if grab:
                name = m.get("label") or m.get("kind")
                if free:
                    mark_grabbable(gl)
                tip = (f"{name}: {m['locked']}" if not free
                       else f"{name}: drag to move it" if m.get("keep") and not m.get("open")
                       else f"{name}: drag to move it, right-click for its menu")
                halo.setToolTip(tip)
                gl.setToolTip(tip)
            if m.get("label"):
                self._label(anchor, m["label"], self.pal["text"], dx=8)
            self._marker_items[i] = anchor

    # -- Rung 2: cut-out previews + their contact handles --
    def _draw_cutout_overlays(self, w, h):
        """The attached foregrounds ON the art (drawn right after the backdrop, before every
        instrument): a full-frame cut-out fills the frame inert; a snip sits at its rect with
        ALPHA-MASKED hit testing (a press on its transparent surround falls through to tracing/
        panning — only the object itself grabs)."""
        from PySide6.QtWidgets import QGraphicsPixmapItem
        for c in self._cutouts:
            pm = c.get("pixmap")
            if pm is None or pm.isNull():
                continue
            it = self._scene.addPixmap(pm)
            it.setData(0, "cutoutimg")
            it.setData(1, c["i"])
            r = c.get("rect")
            if r is None:                          # full-frame: registered art, inert
                it.setTransform(QTransform.fromScale(w / pm.width(), h / pm.height()))
                it.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            else:
                x, y, rw, rh = r
                it.setTransform(QTransform.fromScale(rw / pm.width(), rh / pm.height()))
                it.setPos(x, y)
                if c.get("locked"):
                    it.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                else:                              # the object's pixels grab; its sky doesn't
                    it.setShapeMode(QGraphicsPixmapItem.ShapeMode.MaskShape)
                    if self._trace_mode or self._contact_mode:   # where a press drags it (V6)
                        mark_grabbable(it)         # the move cursor follows the opaque pixels
                self._cutout_items[c["i"]] = it

    def _draw_cutout_handles(self):
        """Contact anchors, drawn AFTER the trace so they sit topmost — grab furniture must
        never hide under a leg it happens to cross (the behaviordoc handles-last law)."""
        for c in self._cutouts:
            cx, cy = c["contact"]
            color = QColor(self.pal["error"] if c.get("bad") else self.pal["warn"])
            anchor = self._scene.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
            anchor.setPos(cx, cy)
            anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
            anchor.setData(0, "cutoutpt")
            anchor.setData(1, c["i"])
            r = self._k(5)
            dia = QPolygonF([QPointF(0, -r), QPointF(r, 0), QPointF(0, r), QPointF(-r, 0)])
            grab = self._trace_mode or self._contact_mode   # the press gate's modes only (V6)
            halo = QPainterPath()
            halo.addPolygon(dia)
            halo.closeSubpath()
            self._halo(anchor, halo, grab, hollow=bool(c.get("bad")))
            gl = self._child(self._scene.addPolygon(dia), anchor)
            gl.setPen(self._ring_pen())
            if c.get("bad"):                       # INVALID speaks by shape too: hollow (V13)
                gl.setPen(QPen(color, self._k(2.2)))
                gl.setBrush(QBrush(Qt.BrushStyle.NoBrush))
            else:
                gl.setBrush(QBrush(color))
            if grab:
                mark_grabbable(gl)                 # the anchor re-tunes in trace + contact modes
            if c.get("label"):
                self._label(anchor, str(c["label"]) + (" ✕" if c.get("bad") else ""),
                            self._ink["error_text"] if c.get("bad") else self.pal["text"],
                            dx=8)
            anchor.setToolTip("the floor-contact anchor — occlusion flips here; drag to re-anchor"
                              + (" (INVALID: no floor under it)" if c.get("bad") else ""))
            self._contact_items[c["i"]] = anchor

    # -- Rung 4: trigger regions drawn on the art --
    def _zone_y(self, x, z):
        """The render-frame height a zone corner sits at: the walkmesh's floor under (x, z)
        when a surface is loaded (nearest-vertex fallback covers off-mesh corners — normal
        donor layout), the y=0 plane otherwise."""
        if self._surface_tris:
            eye = tuple(_cam.decompose(self._cam)["C"]) if self._cam is not None else None
            y = imagefield.floor_y_at(self._surface_tris, x, z, eye)
            if y is not None:
                return y
        return 0.0

    def _zone_px(self, x, z):
        """A zone corner's canvas pixel (raises ImageFieldError behind the camera)."""
        return imagefield.world_point_to_click(self._cam, (x, self._zone_y(x, z), z))

    def _px_to_zone_world(self, c, h_hint=0.0):
        """Canvas point -> the (x, z) a zone corner lands at: the walkmesh raycast when the
        pixel hits it (you click what you see), else the plane at the nearest floor height —
        a zone corner is a PLAN-space object and may legitimately hang off the mesh. Raises
        ImageFieldError at/above the horizon (the standing refusal, never a clamp)."""
        if self._surface_tris:
            try:
                hit = imagefield.click_to_surface(self._cam, self._surface_tris,
                                                  (c.x(), c.y()))
                return (hit["pos"][0], hit["pos"][2])
            except imagefield.ImageFieldError:
                x, z = imagefield.click_to_plane(self._cam, (c.x(), c.y()), h_hint)
                y = imagefield.floor_y_at(self._surface_tris, x, z)
                if y is not None and abs(y - h_hint) > 1e-6:   # one refine pass: land on the
                    x, z = imagefield.click_to_plane(self._cam, (c.x(), c.y()), y)  # real floor
                return (x, z)
        return imagefield.click_to_world(self._cam, (c.x(), c.y()))

    def _region_row(self, i):
        return next((r for r in self._regions if r["i"] == i), None)

    def _region_pts_px(self, quad):
        """Every corner's canvas pixel, or None if any corner is unprojectable."""
        try:
            return [self._zone_px(x, z) for x, z in quad]
        except imagefield.ImageFieldError:
            return None

    def _draw_regions(self):
        """The fed trigger regions ON the art (any mode — they are doc truth, like markers):
        the quad the author drew, its engine-fan DISAGREEMENT painted (dead zone = error
        hatch, over-trigger spill = warn wash — the law rendered, not just accepted), and a
        gateway's walk-out edge (q0→q1, the edge ``CalculateExitPosition`` walks the player
        across) marked with a zoom-immune chevron. Kind speaks by SHAPE: gateways solid,
        events dashed."""
        if not self._regions or self._cam is None:
            return
        sc, pal = self._scene, self.pal
        for r in self._regions:
            surface = r.get("kind") == "surface"
            picks, pick_px = self._draw_surface_picks(r) if surface else ([], None)
            if r.get("quad") is None:              # a surface held to a floor alone: its triangles
                if pick_px is not None:            # are its whole picture; the label still opens
                    self._region_quadless_label(r, pick_px, picks)   # its menu
                continue
            pts = self._region_pts_px(r["quad"])
            if pts is None or len(pts) < (3 if surface else 4):
                continue
            i = r["i"]
            warn = r.get("warn")
            # A row the host LOCKS (``locked`` = its reason: the Trace tab's view of the
            # project's own doors) is context: drawn quieter, never a grab handle, no corner
            # handles, no menu -- the canvas must not advertise a gesture the host always
            # refuses (the markers' contract, batch 4).
            locked = r.get("locked")
            chosen = i in self._sel_regions           # the selection: heavier, and in the focus
            color = QColor(pal["warn"] if warn else pal["muted"] if locked     # token unless a warning
                           else self._ink["focus"] if chosen else pal["accent"])   # holds the hue
            case, pen = self._cased_pen(color, 3.2 if chosen else 1.6,
                                        [5, 3] if r.get("kind") == "event"
                                        else [1.5, 2.5] if surface else None)
            fill = QColor(color)
            fill.setAlpha(22)
            poly = QPolygonF([QPointF(x, y) for x, y in pts])
            cpoly = sc.addPolygon(poly, case)
            cpoly.setData(0, "casing")
            self._region_case_items[i] = [cpoly]
            it = sc.addPolygon(poly, pen, QBrush(fill))
            it.setData(0, "regionquad")
            it.setData(1, i)
            tip = warn_tip(r.get("label") or f"zone {i}", warn)
            if locked:
                tip += f"\n{locked}"
            it.setToolTip(tip)
            if self._region_mode and not locked:
                mark_grabbable(it)
            # the fan audit, painted: what the engine tests vs what the author drew (not for a
            # locked row: it cannot be reshaped here, and its own tab paints its law)
            audit = ({"gap": 0.0, "spill": 0.0} if locked or surface
                     else imagefield.zone_fan_audit(r["quad"]))
            law_items = list(picks)                # a surface's picked triangles re-judge on release
            if max(audit["gap"], audit["spill"]) > 0.02:
                drawn = QPainterPath()
                drawn.addPolygon(poly)
                drawn.closeSubpath()
                fan = QPainterPath()
                for t in imagefield.fan_triangles(r["quad"]):
                    tp = self._region_pts_px(list(t))
                    if tp is None:
                        continue
                    p = QPainterPath()
                    p.addPolygon(QPolygonF([QPointF(x, y) for x, y in tp]))
                    p.closeSubpath()
                    fan = fan.united(p)
                if audit["gap"] > 0.02:
                    g = QColor(pal["error"])
                    g.setAlpha(70)
                    gi = sc.addPath(drawn.subtracted(fan), QPen(Qt.PenStyle.NoPen), QBrush(g))
                    gi.setData(0, "regiongap")
                    gi.setData(1, i)
                    gi.setToolTip(f"DEAD ZONE (~{audit['gap']:.0%} of the drawn area): the "
                                  f"engine's IsInQuad fan never tests here — the trigger "
                                  f"silently won't fire. Use a convex quad (collinear points "
                                  f"are the usual cause).")
                    law_items.append(gi)
                if audit["spill"] > 0.02:
                    s = QColor(pal["warn"])
                    s.setAlpha(55)
                    si = sc.addPath(fan.subtracted(drawn), QPen(Qt.PenStyle.NoPen), QBrush(s))
                    si.setData(0, "regionspill")
                    si.setData(1, i)
                    si.setToolTip(f"OVER-TRIGGER (~{audit['spill']:.0%} of what actually "
                                  f"fires): the engine's fan covers this un-drawn area too — "
                                  f"a non-convex or self-crossing quad fires past its own "
                                  f"outline. Make the quad convex.")
                    law_items.append(si)
            self._region_law_items[i] = law_items
            if r.get("kind") == "gateway":
                (x0, y0), (x1, y1) = pts[0], pts[1]
                ecase, epen = self._cased_pen(color, 3.2)
                cedge = sc.addLine(x0, y0, x1, y1, ecase)
                cedge.setData(0, "casing")
                self._region_case_items[i].append(cedge)
                edge = sc.addLine(x0, y0, x1, y1, epen)
                edge.setData(0, "regionedge")
                edge.setData(1, i)
                edge.setToolTip("the walk-out edge (drawn thick, with an arrow): the exit walks "
                                "the player across this edge into the fade"
                                + ("" if locked else " — right-click the zone to move it to the "
                                                     "next edge"))
                self._region_edge_items[i] = edge
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                cx = sum(p[0] for p in pts) / len(pts)
                cy = sum(p[1] for p in pts) / len(pts)
                ex, ey = mx - cx, my - cy              # outward = away from the quad's centre
                el = (ex * ex + ey * ey) ** 0.5 or 1.0
                anchor = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
                anchor.setPos(mx, my)
                anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
                anchor.setData(0, "regionchevron")
                anchor.setData(1, i)
                ux, uy = ex / el, ey / el
                ux, uy = self._k(ux), self._k(uy)  # the chevron at the dial (V15)
                tipx, tipy = 7 * ux, 7 * uy
                px, py = -uy, ux
                chev = QPolygonF([QPointF(tipx, tipy),
                                  QPointF(4 * px - 2 * ux, 4 * py - 2 * uy),
                                  QPointF(-4 * px - 2 * ux, -4 * py - 2 * uy)])
                halo = QPainterPath()
                halo.addPolygon(chev)
                halo.closeSubpath()
                self._halo(anchor, halo)
                gl = self._child(sc.addPolygon(chev), anchor)
                gl.setPen(self._ring_pen())
                gl.setBrush(QBrush(color))
            # the label, zoom-immune at the quad's centre
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            lab = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
            lab.setPos(cx, cy)
            lab.setFlag(lab.GraphicsItemFlag.ItemIgnoresTransformations)
            lab.setData(0, "regionlabel")
            lab.setData(1, i)
            if r.get("label") or warn:             # a warned zone wears the alert MARK (no glyph)
                self._label(lab, str(r.get("label") or ""),
                            self._ink["warn_text"] if warn else pal["text"], tip=tip,
                            mark="warn" if warn else None)
            self._region_items[i] = it
            self._region_label_items[i] = lab

    def _draw_surface_picks(self, r):
        """A surface row's picked triangles, filled -- what the build marks (the host judged them
        through ``build.surface_picks``, the build's own pick). Returns ``(items, centre px)``; the
        items join the row's law overlays, so a drag hides them until the release re-judges."""
        sc, pal = self._scene, self.pal
        color = QColor(pal["warn"] if r.get("warn") else pal["accent"])
        fill = QColor(color)
        fill.setAlpha(100)                         # over the footprint's own 26: the marked set reads
        tip = warn_tip(r.get("label") or "surface", r.get("warn"))
        items, cx = [], []
        for tri in r.get("picked") or ():
            try:
                pts = [imagefield.world_point_to_click(self._cam, p) for p in tri]
            except imagefield.ImageFieldError:
                continue
            it = sc.addPolygon(QPolygonF([QPointF(x, y) for x, y in pts]),
                               QPen(Qt.PenStyle.NoPen), QBrush(fill))
            it.setData(0, "surfacetri")
            it.setData(1, r["i"])
            it.setToolTip(tip)
            items.append(it)
            cx.append((sum(p[0] for p in pts) / 3, sum(p[1] for p in pts) / 3))
        centre = ((sum(p[0] for p in cx) / len(cx), sum(p[1] for p in cx) / len(cx)) if cx
                  else None)
        return items, centre

    def _region_quadless_label(self, r, at, picks):
        """The label of a surface row with no outline (held to a floor alone), at its triangles'
        centre -- the one handle it has: right-click it for the row's menu."""
        sc = self._scene
        i, warn = r["i"], r.get("warn")
        lab = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
        lab.setPos(*at)
        lab.setFlag(lab.GraphicsItemFlag.ItemIgnoresTransformations)
        lab.setData(0, "regionlabel")
        lab.setData(1, i)
        tip = warn_tip(r.get("label") or "surface", warn)
        self._label(lab, str(r.get("label") or ""),          # a warned row wears the alert MARK (no glyph)
                    self._ink["warn_text"] if warn else self.pal["text"], tip=tip,
                    mark="warn" if warn else None)
        self._region_label_items[i] = lab
        self._region_law_items[i] = list(picks)

    def _draw_pending_region(self):
        """The quad mid-draw: accepted corners + the legs between them (the 4th click
        completes and emits — nothing here persists past it)."""
        if not self._region_mode or not self._pending_region or self._cam is None:
            return
        sc, pal = self._scene, self.pal
        pts = self._region_pts_px(self._pending_region)
        if pts is None:
            return
        case, pen = self._cased_pen(pal["accent"], 1.6)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            sc.addLine(ax, ay, bx, by, case).setData(0, "casing")
            ln = sc.addLine(ax, ay, bx, by, pen)
            ln.setData(0, "regionpending")
        for n, (x, y) in enumerate(pts):
            anchor = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
            anchor.setPos(x, y)
            anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
            anchor.setData(0, "regionpending")
            hr = self._k(_HANDLE_R)
            box = QRectF(-hr, -hr, 2 * hr, 2 * hr)
            halo = QPainterPath()
            halo.addEllipse(box)
            self._halo(anchor, halo)
            dot = self._child(sc.addEllipse(box), anchor)
            dot.setPen(self._ring_pen())
            dot.setBrush(QBrush(QColor(pal["accent"])))
            self._label(anchor, str(n), pal["text"])

    def _draw_region_handles(self):
        """Corner handles, region mode only, TOPMOST (the handles-last law): squares (a
        vertex-dot is a trace thing). No corner INDEX labels: four per quad overprinted every
        far-back zone into an unreadable cluster (P21), and the order they spoke for -- the
        walk-out edge, corners 0->1 -- is already drawn, as the gateway's chevron edge."""
        if not self._region_mode or not self._regions or self._cam is None:
            return
        sc = self._scene
        for r in self._regions:
            if r.get("quad") is None:              # a surface held to a floor alone: no outline
                continue
            pts = self._region_pts_px(r["quad"])
            if pts is None or r.get("locked"):     # a locked row has no handles to grab
                continue
            color = QColor(self.pal["warn"] if r.get("warn") else self.pal["accent"])
            for ci, (x, y) in enumerate(pts):
                anchor = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
                anchor.setPos(x, y)
                anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
                anchor.setData(0, "regionpt")
                anchor.setData(1, (r["i"], ci))
                hr = self._k(_HANDLE_R)
                box = QRectF(-hr, -hr, 2 * hr, 2 * hr)
                halo = QPainterPath()
                halo.addRect(box)
                self._halo(anchor, halo, grab=True)
                sq = self._child(sc.addRect(box), anchor)
                sq.setPen(self._ring_pen())
                sq.setBrush(QBrush(color))
                mark_grabbable(sq)
                self._region_handle_items[(r["i"], ci)] = anchor

    def _region_h_hint(self, quad):
        """The drag/click plane height for a region: its corners' mean floor height (one
        stable plane per gesture — a corner sliding between stacked floors mid-drag would
        judder)."""
        ys = [self._zone_y(x, z) for x, z in quad]
        return sum(ys) / len(ys) if ys else 0.0

    def _begin_region_corner_drag(self, i, ci):
        r = self._region_row(i)
        if r is None or (i, ci) not in self._region_handle_items:
            return False
        quad = [tuple(p) for p in r["quad"]]
        self._drag = {"kind": "rpt", "i": i, "ci": ci, "quad": quad,
                      "start": list(quad), "h": self._region_h_hint(quad)}
        self._hide_region_law(i)
        self._update_coords()
        return True

    def _begin_region_quad_drag(self, i, grab_canvas):
        r = self._region_row(i)
        if r is None or i not in self._region_items or r.get("locked"):
            return False
        quad = [tuple(p) for p in r["quad"]]
        h = self._region_h_hint(quad)
        try:
            gw = self._px_to_zone_world(grab_canvas, h)
        except imagefield.ImageFieldError:
            return False
        self._drag = {"kind": "rquad", "i": i, "quad": quad, "start": list(quad),
                      "grab": gw, "h": h}
        self._hide_region_law(i)
        self._update_coords()
        return True

    def _hide_region_law(self, i):
        for it in self._region_law_items.get(i, []):
            it.setVisible(False)                   # stale mid-drag; the release rebuild re-judges

    def _move_region_items(self, i, quad):
        """One live drag step's redraw: the polygon, the walk-out edge, the handles, and the
        label follow the quad; the law overlays stay hidden until the release re-judge."""
        pts = self._region_pts_px(quad)
        if pts is None:
            return
        poly = QPolygonF([QPointF(x, y) for x, y in pts])
        if i in self._region_items:
            self._region_items[i].setPolygon(poly)
        if i in self._region_edge_items:
            self._region_edge_items[i].setLine(pts[0][0], pts[0][1], pts[1][0], pts[1][1])
        for k, case in enumerate(self._region_case_items.get(i, [])):   # casings ride along
            if k == 0:
                case.setPolygon(poly)
            else:
                case.setLine(pts[0][0], pts[0][1], pts[1][0], pts[1][1])
        for ci, (x, y) in enumerate(pts):
            a = self._region_handle_items.get((i, ci))
            if a is not None:
                a.setPos(x, y)
        lab = self._region_label_items.get(i)
        if lab is not None:
            lab.setPos(sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def _region_menu(self, i, global_pos):
        """The region list-op menu, behind a seam (tests drive the choice without a popup)."""
        from PySide6.QtWidgets import QMenu
        r = self._region_row(i)
        if r is None:
            return
        menu = QMenu(self)
        tgt = rot = word = opn = None
        if r.get("kind") == "gateway":
            tgt = menu.addAction("Set gateway target…")
            rot = menu.addAction("Walk-out edge → next edge (rotate corners)")
        elif r.get("kind") == "surface":           # what it marks + its floor: the Editor form's
            opn = menu.addAction("Edit in the Editor…") if r.get("open") else None
        else:
            word = menu.addAction("Set message…")
        rm = menu.addAction(f"Delete {r.get('label') or f'zone {i}'}")
        self.menu_opening.emit("region", i)        # the host binds the answer to this feed
        try:
            act = self._exec_menu(menu, global_pos)
            if act is None:                        # nothing chosen (and an entry this menu lacks
                return                             # is None too, so None is never compared below)
            if act is tgt:
                self.region_retarget.emit(i)
            elif act is opn:
                self.region_opened.emit(i)
            elif act is word:
                self.region_reword.emit(i)
            elif act is rot:
                q = [tuple(p) for p in r["quad"]]
                self.region_changed.emit(i, q[1:] + q[:1])
            elif act is rm:
                self.region_deleted.emit(i)
        finally:
            self.menu_closed.emit()
            menu.deleteLater()                     # its answer has run: no dead menu per right-click

    def _exec_menu(self, menu, global_pos):
        """Run a list-op menu and return the action chosen, or None (a seam: a test chooses one
        without a popup, and can re-feed the host while it is 'open'). Every menu here is a child
        of this long-lived canvas, so its caller frees it (``deleteLater``) once the answer has run
        -- the region, marker and vertex menus alike; each right-click used to leave one more."""
        return menu.exec(global_pos)

    def _resolve_data(self, item, tag):
        """Resolve a press hit to ``tag``'s payload from the hit item ALONE. NEVER walk
        parentItem() here: when it returns None (any tag-miss hit — the art, a leg, the
        frame) shiboken flips the wrapper Python-owned, and the wrapper's death then
        DELETES the C++-owned item (studies/pyside-gc-crash). Children carry their
        anchor's tag in data slots 2/3 (``_child`` stamps them), so the hit itself
        always holds the answer."""
        try:
            if item is not None:
                if item.data(0) == tag:
                    return item.data(1)
                if item.data(2) == tag:
                    return item.data(3)
        except RuntimeError:                       # a stale itemAt wrapper: treat as a miss
            pass
        return None

    def _surface_payload(self, hit):
        """The ``surface_clicked`` dict: the VISIBLE hit first-class (its (x, z) is what
        placement writes), every stacked hit listed nearest-first — ``len(stacked) > 1`` means
        a bridge/floor stack under this pixel, and hosts disambiguate rather than guess."""
        fl = self._surface_floors

        def row(s, ti, pos):
            return {"pos": pos, "xz": (pos[0], pos[2]),
                    "floor": fl[ti] if ti < len(fl) else None, "tri": ti, "s": s}

        rows = [row(*h) for h in hit["hits"]]
        top = dict(rows[0])
        top["stacked"] = rows
        return top

    # -- Rung 1: the trace layer --
    def _trace_worlds(self):
        """Per-vertex world (X, Z), or None where the vertex has no floor under it (above the
        horizon after a pitch change, or no camera). Derived per render — canvas px stay the
        truth, so a camera swap re-judges every vertex instead of silently mis-projecting."""
        out = []
        for p in self._trace:
            if self._cam is None:
                out.append(None)
                continue
            try:
                out.append(imagefield.click_to_world(self._cam, p))
            except imagefield.ImageFieldError:
                out.append(None)
        return out

    def _draw_trace(self):
        self._trace_items = []
        if not (self._trace_mode or self._contact_mode or self._region_mode) or not self._trace:
            return                             # contact + region modes keep the polygon VISIBLE,
                                               # inert: a door belongs on the walkable edge (T29)
        pal, sc = self.pal, self._scene
        worlds = self._trace_worlds()
        case, pen = self._cased_pen(pal["accent"], 1.6)   # cosmetic: legs survive fit zoom
        pts = [QPointF(cx, cy) for cx, cy in self._trace]
        legs = [(a, b, pen) for a, b in zip(pts, pts[1:])]
        if len(pts) > 2:                           # the closing leg, dashed (the tracer's idiom)
            dash = QPen(pen)
            dash.setDashPattern([4, 4])
            legs.append((pts[-1], pts[0], dash))
        for a, b, _ in legs:                       # casings first, under every leg
            sc.addLine(a.x(), a.y(), b.x(), b.y(), case).setData(0, "casing")
        for a, b, p in legs:
            ln = sc.addLine(a.x(), a.y(), b.x(), b.y(), p)
            ln.setData(0, "traceline")
        self._draw_outset(worlds)
        if self._region_mode:
            return                             # the edge only: dots + indices are trace furniture
        for i, (cx, cy) in enumerate(self._trace):
            bad = worlds[i] is None
            color = QColor(pal["error"] if bad else pal["accent"])
            anchor = sc.addRect(QRectF(0, 0, 0, 0), QPen(Qt.PenStyle.NoPen))
            anchor.setPos(cx, cy)
            anchor.setFlag(anchor.GraphicsItemFlag.ItemIgnoresTransformations)
            anchor.setData(0, "tracept")
            anchor.setData(1, i)
            hr = self._k(_HANDLE_R)
            box = QRectF(-hr, -hr, 2 * hr, 2 * hr)
            halo = QPainterPath()
            halo.addEllipse(box)
            self._halo(anchor, halo, grab=self._trace_mode, hollow=bad)
            dot = self._child(self._scene.addEllipse(box), anchor)
            if bad:                                # INVALID speaks by SHAPE as well as colour:
                dot.setPen(QPen(color, self._k(2.2)))   # a hollow ring and a ✕ (V13)
                dot.setBrush(QBrush(Qt.BrushStyle.NoBrush))
            else:
                dot.setPen(self._ring_pen())
                dot.setBrush(QBrush(color))
            self._label(anchor, f"{i} ✕" if bad else str(i),
                        self._ink["error_text"] if bad else pal["text"])
            if self._trace_mode:                   # vertices drag only while TRACING (contact
                mark_grabbable(dot)                # mode renders them inert context)
            if bad:
                anchor.setToolTip("above the horizon — the build will refuse this vertex")
            self._trace_items.append({"anchor": anchor, "i": i})

    def _draw_outset(self, worlds):
        """The +48u collision-outset ring the build will actually emit: the build's OWN ring
        (``imagefield.walk_edge`` -- repeats dropped, sharp tips bevelled), re-projected per
        vertex. Suspended while any vertex is invalid, and for an outline the build refuses —
        a preview computed from partial geometry would lie."""
        if len(worlds) < 3 or any(w is None for w in worlds):
            return
        try:
            grown = imagefield.walk_edge([tuple(w) for w in worlds])
            ring = [imagefield.world_to_click(self._cam, g) for g in grown]
        except imagefield.ImageFieldError:
            return
        poly = QPolygonF([QPointF(cx, cy) for cx, cy in ring])
        case, pen = self._cased_pen(QColor(255, 255, 255), 1.2, [2, 3])   # a light line on a
        self._scene.addPolygon(poly, case).setData(0, "casing")          # dark underlay
        it = self._scene.addPolygon(poly, pen)
        it.setData(0, "outset")
        it.setToolTip(f"+{imagefield.COLLISION_OUTSET:g}u collision outset — the walkmesh "
                      f"edge the build emits so the player centre reaches the visual edge")

    # -- trace gestures: press resolves a handle, move updates ONLY the grabbed items, release
    # commits ONE callback and the re-render redraws everything (the StageCanvas contract)
    def _resolve_vertex(self, item):
        i = self._resolve_data(item, "tracept")    # the hit alone — see _resolve_data
        return None if i is None else int(i)

    def _begin_vertex_drag(self, i):
        if not 0 <= i < len(self._trace_items):
            return False
        self._drag = {"kind": "vertex", "i": i, "pt": tuple(self._trace[i])}
        self._update_coords()
        return True

    def _begin_contact_drag(self, i):
        c = next((c for c in self._cutouts if c["i"] == i), None)
        if c is None or i not in self._contact_items:
            return False
        self._drag = {"kind": "cpt", "i": i, "pt": tuple(c["contact"]), "start": tuple(c["contact"])}
        self._update_coords()
        return True

    def _begin_cutout_drag(self, i, grab):
        """``grab`` = the press point in canvas px; the snip drags by its grabbed spot, never
        snapping its corner to the cursor."""
        c = next((c for c in self._cutouts if c["i"] == i), None)
        if c is None or c.get("rect") is None or c.get("locked") or i not in self._cutout_items:
            return False
        x, y, w, h = c["rect"]
        self._drag = {"kind": "cimg", "i": i, "grab": (grab.x() - x, grab.y() - y),
                      "pt": (x, y), "start": (x, y), "wh": (w, h)}
        self._update_coords()
        return True

    def _begin_marker_drag(self, i):
        if not 0 <= i < len(self._markers) or i not in self._marker_items:
            return False
        p = self._marker_items[i].pos()
        self._drag = {"kind": "marker", "i": i, "pt": (p.x(), p.y())}
        self._update_coords()
        return True

    def _marker_menu(self, i, global_pos):
        """The marker's list-op menu, behind a seam (tests drive the choice without a popup).
        The host owns the delete -- and refuses what it may not delete, saying why."""
        from PySide6.QtWidgets import QMenu
        if not 0 <= i < len(self._markers):
            return
        m = self._markers[i]
        menu = QMenu(self)
        op = menu.addAction("Open in the Editor") if m.get("open") else None
        rm = None if m.get("keep") else menu.addAction(f"Delete {m.get('label') or m.get('kind')}")
        self.menu_opening.emit("marker", i)        # the host binds the answer to this feed
        try:
            act = self._exec_menu(menu, global_pos)
            if act is None:
                return
            if act is op:
                self.marker_opened.emit(i)
            elif act is rm:
                self.marker_deleted.emit(i)
        finally:
            self.menu_closed.emit()
            menu.deleteLater()                     # its answer has run: no dead menu per right-click

    def _drag_canvas(self, cx, cy):
        """One drag step, CANVAS px (tests drive this directly — the testable seam)."""
        d = self._drag
        if not d:
            return
        if d.get("kind") == "marker":
            d["pt"] = (cx, cy)
            self._marker_items[d["i"]].setPos(cx, cy)
        elif d.get("kind") == "cpt":
            d["pt"] = (cx, cy)
            self._contact_items[d["i"]].setPos(cx, cy)
        elif d.get("kind") == "cimg":
            d["pt"] = (cx - d["grab"][0], cy - d["grab"][1])
            self._cutout_items[d["i"]].setPos(*d["pt"])
        elif d.get("kind") == "rpt":
            try:
                w = self._px_to_zone_world(QPointF(cx, cy), d["h"])
            except imagefield.ImageFieldError:
                return                             # above the horizon: the corner stays put
            d["quad"][d["ci"]] = w
            self._move_region_items(d["i"], d["quad"])
        elif d.get("kind") == "rquad":
            try:
                w = self._px_to_zone_world(QPointF(cx, cy), d["h"])
            except imagefield.ImageFieldError:
                return
            dx, dz = w[0] - d["grab"][0], w[1] - d["grab"][1]
            d["quad"] = [(x + dx, z + dz) for x, z in d["start"]]
            self._move_region_items(d["i"], d["quad"])
        else:
            d["pt"] = (cx, cy)
            self._trace_items[d["i"]]["anchor"].setPos(cx, cy)
        self._update_coords()

    def _end_vertex_drag(self):
        """Release commits ONE emission per gesture, per drag kind (the StageCanvas contract)."""
        d, self._drag = self._drag, None
        self._coords.hide()
        if not d:
            return
        self._hint.hide()                          # a drag, too, is the first gesture (P18)
        if d.get("kind") == "marker":              # re-raycast where it was let go (P16)
            m = self._markers[d["i"]]
            try:
                hit = imagefield.click_to_surface(self._cam, self._surface_tris, d["pt"])
            except imagefield.ImageFieldError as e:
                self._rebuild()                    # it goes back where the document has it
                self.click_refused.emit(f"{m.get('label') or m.get('kind')} is back where it "
                                        f"was — {e}")
                return
            self.marker_moved.emit(d["i"], self._surface_payload(hit))
            self._rebuild()                        # document truth: the host's re-feed moves it
            return
        if d.get("kind") == "cpt":
            if d["pt"] != d["start"]:
                self.contact_moved.emit(d["i"], round(d["pt"][0], 1), round(d["pt"][1], 1))
            return
        if d.get("kind") == "cimg":
            if d["pt"] != d["start"]:
                self.cutout_moved.emit(d["i"], round(d["pt"][0], 1), round(d["pt"][1], 1))
            return
        if d.get("kind") in ("rpt", "rquad"):
            if d["quad"] != d["start"]:
                self.region_changed.emit(
                    d["i"], [(round(x, 1), round(z, 1)) for x, z in d["quad"]])
            self._rebuild()                        # document truth: a host that took the change
            return                                 # re-fed it; one that refused it did not (V10)
        if d["pt"] != tuple(self._trace[d["i"]]):
            if self._cam is not None:              # the click's own refusal, for a drag (V7)
                try:
                    imagefield.click_to_world(self._cam, d["pt"])
                except imagefield.ImageFieldError as e:
                    self._rebuild()                # the vertex goes back where it was
                    self.click_refused.emit(str(e))
                    return
            pts = list(self._trace)
            pts[d["i"]] = (round(d["pt"][0], 1), round(d["pt"][1], 1))
            self._commit_floor(pts)

    def _delete_vertex(self, i):
        if 0 <= i < len(self._trace):
            self._commit_floor(self._trace[:i] + self._trace[i + 1:])

    def _commit_floor(self, pts):
        """Every completed gesture funnels here: re-render, then exactly ONE host callback."""
        self._trace = [tuple(p) for p in pts]
        self._rebuild()
        if self.on_floor:
            self.on_floor(list(self._trace))

    def _update_coords(self):
        d = self._drag
        if not d:
            return
        kind = d.get("kind", "vertex")
        if kind in ("rpt", "rquad"):
            q = d["quad"]
            if kind == "rpt":                      # (no corner number: the art draws none)
                x, z = q[d["ci"]]
                head = f"zone {d['i']} · corner at world x {x:.0f} · z {z:.0f}"
            else:
                cx0 = sum(p[0] for p in q) / len(q)
                cz0 = sum(p[1] for p in q) / len(q)
                head = f"zone {d['i']} · centre x {cx0:.0f} · z {cz0:.0f}"
            self._coords.setText(head)
            self._coords.show()
            self._place_hint()
            return
        cx, cy = d["pt"]
        if kind == "marker":
            m = self._markers[d["i"]]
            head = str(m.get("label") or m.get("kind"))
            try:
                hit = imagefield.click_to_surface(self._cam, self._surface_tris, (cx, cy))
                head += f" · world x {hit['pos'][0]:.0f} · z {hit['pos'][2]:.0f}"
            except imagefield.ImageFieldError:
                head += " · off the walkable floor"
            self._coords.setText(head)
            self._coords.show()
            self._place_hint()
            return
        if kind == "cimg":
            self._coords.setText(f"fg{d['i']} · canvas {cx:.0f},{cy:.0f}")
            self._coords.show()
            self._place_hint()
            return
        who = f"fg{d['i']} contact" if kind == "cpt" else f"vertex {d['i']}"
        head = f"{who} · canvas {cx:.0f},{cy:.0f}"
        if self._cam is not None:
            try:
                X, Z = imagefield.click_to_world(self._cam, (cx, cy))
                head += f" · world x {X:.0f} · z {Z:.0f}"
            except imagefield.ImageFieldError:
                head += " · above the horizon"
        self._coords.setText(head)
        self._coords.show()
        self._place_hint()

    def _vertex_menu(self, i, global_pos):
        """The list-op menu, behind the exec seam so tests drive the choice without a popup. Its
        answer is the canvas's OWN (the trace it holds), so the canvas judges it: a floor re-fed
        while the menu was open (``set_floor`` and every commit replace the list) gets no delete at
        that index on the NEW floor -- it is said instead (audit :101).

        DEFENSIVE: no path re-feeds the floor under this menu today. Every ``set_floor`` caller (the
        Trace tab's load_image, undo/redo, Clear, load_trace, load_project, a commit) runs from a
        gesture the popup's own loop holds back, and nothing queued (a Generate finishing, the open-
        field offer) touches the floor. It is one identity check, kept so that a re-feed added
        later cannot delete a vertex of a floor the author never right-clicked."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        rm = menu.addAction(f"Delete vertex {i}")
        trace = self._trace
        try:
            act = self._exec_menu(menu, global_pos)
            if act is not rm:
                return
            if self._trace is not trace:
                self.click_refused.emit(f"The floor changed while the menu was open — vertex {i} "
                                        f"was not deleted.")
                return
            self._delete_vertex(i)
        finally:
            menu.deleteLater()                     # its answer has run: no dead menu per right-click

    # -- view grammar (the atlas family's) --
    def _fit(self):
        """Fit the frame to the view. Measured from ``maximumViewportSize()`` -- the viewport
        as if no scrollbar had range -- never from the live viewport, which a zoomed
        transform's scrollbars have shrunk (Ctrl+0 from a zoomed view fitted ~2% small, V4).
        The fit is a STATE the view stays in (``_fit_zoom``) until the author picks their own
        zoom, so a layout change re-fits instead of cropping the art (T24)."""
        r = self._scene.sceneRect()
        if r.isEmpty():
            return
        m = self.maximumViewportSize()
        vw, vh = max(1, m.width()), max(1, m.height())
        z = min(vw / max(1.0, r.width()), vh / max(1.0, r.height())) * 0.97
        z = max(_ZOOM_MIN, min(_ZOOM_MAX, z))
        self.resetTransform()
        self.scale(z, z)
        self._zoom = z
        self._fit_zoom = z
        self.centerOn(r.center())
        self._decollide_labels()                   # screen-px labels re-negotiate per zoom

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        if self._fit_pending:                      # deferred to the first REAL paint: at set time
            self._fit_pending = False              # the tab may be hidden, the viewport stale
            self._fit()
        super().paintEvent(ev)

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        super().resizeEvent(ev)
        if self._zoom == self._fit_zoom and not self._fit_pending:   # still at the fit:
            self._fit()                                              # follow the layout (T24)
        else:
            self._decollide_labels()               # the right-edge mirror reads the width
        self._place_hint()

    def scrollContentsBy(self, dx, dy):            # noqa: N802 (Qt override)
        """The pills are viewport children and QWidget::scroll moves them with the art: re-pin
        after every scroll (V2; floorplandoc's identical fix)."""
        super().scrollContentsBy(dx, dy)
        self._place_hint()

    def wheelEvent(self, event):                   # noqa: N802 (Qt override)
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            dy = event.angleDelta().y()            # a sideways wheel is not a zoom (V5), and a
            if dy:                                 # touchpad's small deltas are a fraction of
                f = 1.15 ** (dy / 120)             # one 120 detent, not one step each
                z = max(_ZOOM_MIN, min(_ZOOM_MAX, self._zoom * f))
                if z != self._zoom:
                    self.scale(z / self._zoom, z / self._zoom)
                    self._zoom = z
                    self._decollide_labels()
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event):                # noqa: N802 (Qt override)
        if event.key() == Qt.Key.Key_Escape and self._drag:
            self._cancel_drag()                    # Esc aborts a live drag (V8)
            event.accept()
            return
        if (event.key() == Qt.Key.Key_Escape and self._region_mode
                and self._pending_region):
            self._pending_region = []              # abandon the quad mid-draw
            self._rebuild()
            event.accept()
            return
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.key() == Qt.Key.Key_0:
                self._fit()
                event.accept()
                return
            if event.key() == Qt.Key.Key_1:
                self.resetTransform()
                self._zoom = 1.0
                self._decollide_labels()
                event.accept()
                return
        if self._key_gesture(event):
            event.accept()
            return
        super().keyPressEvent(event)

    # -- the keyboard path (E7, E15): ONE grammar for every tool of both tabs. The arrows aim a
    # crosshair; Enter/Space, the Menu key/Shift+F10 and Delete then run the MOUSE's own code at
    # its canvas point (a synthesized press+release, the context-menu handler, that menu's
    # Delete), so everything the mouse refuses there, the keys refuse in the same words. No
    # keyboard dragging: moving a thing by keyboard is Delete, then place it again.
    _ARROWS = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
               Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}

    def _key_gesture(self, event) -> bool:
        k = event.key()
        mods = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        shift = mods == Qt.KeyboardModifier.ShiftModifier
        bare = mods == Qt.KeyboardModifier.NoModifier
        if k in self._ARROWS and (bare or shift):
            self._kb_note_keyboard()
            self._kb_move(*self._ARROWS[k], fine=shift)
            return True
        act = None
        if bare and k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            act = self._kb_click
        elif (bare and k == Qt.Key.Key_Menu) or (shift and k == Qt.Key.Key_F10):
            act = self._kb_menu
        elif bare and k == Qt.Key.Key_Delete:
            act = self._kb_delete
        if act is None:
            return False
        if event.isAutoRepeat():                   # a mouse cannot auto-repeat a click: a held key
            return True                            # acts once (only the arrows repeat)
        self._kb_note_keyboard()
        # The first key shows WHERE it would act -- and so does any key pressed while the
        # crosshair is out of view (a Ctrl+wheel zoom and a pan leave it behind): _kb_move(0, 0)
        # brings it back into view and nothing is clicked or deleted where nobody is looking.
        if self._kb_pt is None or not self.viewport().rect().contains(
                self._kb_viewport_pt().toPoint()):
            self._kb_move(0, 0)
        else:
            act()
        return True

    def _kb_step(self):
        return _KEY_STEP

    def _kb_note_keyboard(self):
        if not self._kb_hint:                      # a key user: the pill (if still up) says the keys
            self._kb_hint = True
            self._hint.setText(self._hint_text())
            self._place_hint()

    def _kb_move(self, dx, dy, fine=False):
        """Aim the crosshair. Its first appearance is the middle of what the view shows; after
        that it is a DOCUMENT point the view follows (ensureVisible from its own scene point)."""
        w, h = self._frame_wh()
        if self._kb_pt is None:
            vp = self.viewport()
            c = self._widget_to_canvas(QPointF(vp.width() / 2, vp.height() / 2))
            x, y = round(c.x()), round(c.y())
        else:
            s = 1 if fine else self._kb_step()
            x, y = self._kb_pt[0] + dx * s, self._kb_pt[1] + dy * s
        self._kb_pt = (float(min(max(x, 0), w - 1)), float(min(max(y, 0), h - 1)))   # on the art
        try:
            if self._kb_item is None:
                self._draw_kb_cross()
            else:
                self._kb_item.setPos(*self._kb_pt)
                self._kb_item.setVisible(self.hasFocus())
        except RuntimeError:                       # a scene rebuilt under a stale wrapper
            self._draw_kb_cross()
        x, y = self._kb_pt
        self.ensureVisible(QRectF(x - 1, y - 1, 2, 2), 24, 24)

    def _kb_viewport_pt(self) -> QPointF:
        return self.viewportTransform().map(QPointF(*self._kb_pt))

    def _kb_click(self):
        """Enter: the mouse's click at the crosshair -- a press and a release that do not
        travel, delivered the way Qt delivers them, so the press resolution (a marker or a handle
        under it) and the click's own refusals are the mouse's, not a copy of them."""
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtWidgets import QApplication
        vp = self.viewport()
        p = self._kb_viewport_pt()
        g = QPointF(vp.mapToGlobal(p))
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        for t, held in ((QEvent.Type.MouseButtonPress, left),
                        (QEvent.Type.MouseButtonRelease, none)):
            QApplication.sendEvent(vp, QMouseEvent(t, p, g, left, held,
                                                   Qt.KeyboardModifier.NoModifier))

    def _kb_menu(self):
        """The Menu key / Shift+F10: the right-click handler at the crosshair."""
        from PySide6.QtGui import QContextMenuEvent
        p = self._kb_viewport_pt().toPoint()
        if self._kb_says_locked(p):
            return
        self.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Reason.Keyboard, p,
                                                self.viewport().mapToGlobal(p)))

    def _kb_says_locked(self, pos) -> bool:
        """A locked zone has no menu and no Delete, and a keyboard author never sees the tooltip
        that says why: when the key lands on one (and on nothing it could act on), say the
        host's reason through the canvas's own refusal signal -- as a locked marker's Delete
        does through its host."""
        if (not (self._region_mode or self._select_mode) or self._pending_region
                or self._menu_target(pos) is not None):
            return False
        for it in self.items(pos):
            for tag in ("regionquad", "regionedge", "regionlabel"):
                ri = self._resolve_data(it, tag)
                why = (self._region_row(int(ri)) or {}).get("locked") if ri is not None else None
                if why:
                    self.click_refused.emit(str(why))
                    return True
        return False

    def _kb_delete(self):
        """Delete: the Delete of the menu of what is under the crosshair. A marker's is always
        sent: the host owns that delete and says why when it refuses one (a locked marker)."""
        p = self._kb_viewport_pt().toPoint()
        if self._kb_says_locked(p):
            return
        t = self._menu_target(p)
        kind, i = t or (None, None)
        if kind == "vertex":
            self._delete_vertex(i)
        elif kind == "region":
            self.region_deleted.emit(i)
        elif kind == "marker":
            self.marker_deleted.emit(i)

    def focusInEvent(self, event):                 # noqa: N802 (Qt override)
        super().focusInEvent(event)
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                              Qt.FocusReason.ShortcutFocusReason):
            self._kb_hint = True
            self._sync_hint()                      # reached by keys: the pill names them
        self._kb_show_cross()

    def focusOutEvent(self, event):                # noqa: N802 (Qt override)
        super().focusOutEvent(event)
        if event.reason() == Qt.FocusReason.PopupFocusReason:
            return                                 # its own menu: still the keyboard's canvas
        if event.reason() != Qt.FocusReason.ActiveWindowFocusReason:
            self._kb_hint = False
            self._hint.setText(self._hint_text())  # re-worded, never re-shown
            self._place_hint()
        self._kb_show_cross()

    def _kb_show_cross(self):
        try:
            if self._kb_item is not None:
                self._kb_item.setVisible(self.hasFocus())
        except RuntimeError:
            self._kb_item = None

    # -- click vs pan: slop, not modes. In trace mode a press ON a handle starts a drag;
    # a slop-click elsewhere appends a vertex; everything else stays a pan.
    def mousePressEvent(self, event):              # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            # EVERY item under the press, topmost-first — never itemAt alone. itemAt returns
            # only the topmost item, so a trace leg / outset ring / label crossing a grabbable
            # thing ATE the press and fell through to pan, while Qt's hover CURSOR looks
            # through cursor-less items — the exact says-Move-but-pans mismatch the owner hit.
            # Kind priority (vertex > contact anchor > snip) matches the furniture's z-order.
            under = self.items(event.position().toPoint())
            if self._place_mode or self._select_mode:   # a placed marker out-ranks the floor (P16)
                for it in under:
                    mi = self._resolve_data(it, "marker")
                    if (mi is not None and not self._markers[int(mi)].get("locked")
                            and self._begin_marker_drag(int(mi))):
                        self._drag["press"] = event.position()   # no travel = a click on it
                        event.accept()
                        return
            if self._trace_mode:
                for it in under:
                    i = self._resolve_vertex(it)
                    if i is not None and self._begin_vertex_drag(i):
                        event.accept()
                        return
            if self._trace_mode or self._contact_mode:   # cut-out furniture drags in both modes
                for it in under:
                    ci = self._resolve_data(it, "cutoutpt")
                    if ci is not None and self._begin_contact_drag(int(ci)):
                        event.accept()
                        return
                for it in under:
                    ci = self._resolve_data(it, "cutoutimg")
                    if ci is not None and self._begin_cutout_drag(
                            int(ci), self._widget_to_canvas(event.position())):
                        self._drag["press"] = event.position()   # a no-travel release may
                        event.accept()                           # still be a click (V9)
                        return
            if self._region_mode and not self._pending_region:   # mid-draw, clicks are corners
                for it in under:                   # corner handles out-rank the quad body
                    pay = self._resolve_data(it, "regionpt")
                    if pay is not None and self._begin_region_corner_drag(*pay):
                        event.accept()
                        return
                for it in under:
                    for tag in ("regionquad", "regionedge"):
                        ri = self._resolve_data(it, tag)
                        if ri is not None and self._begin_region_quad_drag(
                                int(ri), self._widget_to_canvas(event.position())):
                            self._drag["press"] = event.position()   # ...or a corner (P24)
                            event.accept()
                            return
            self._press_pos = event.position()
        super().mousePressEvent(event)             # the pan machinery still runs

    def _cancel_drag(self):
        """Abandon a live drag: the re-render redraws every item from the fed truth, which a
        drag never touches before its release -- so this IS the restore (V3, V8)."""
        self._coords.hide()
        self._rebuild()                            # clears _drag with the scene

    def mouseMoveEvent(self, event):               # noqa: N802 (Qt override)
        if self._drag and not event.buttons() & Qt.MouseButton.LeftButton:
            self._cancel_drag()                    # its release was lost (a modal menu took it):
                                                   # never let a drag follow the HOVER (V3)
        if self._drag:
            sp = self._widget_to_canvas(event.position())
            self._drag_canvas(sp.x(), sp.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):            # noqa: N802 (Qt override)
        if self._drag and event.button() == Qt.MouseButton.LeftButton:
            d = self._drag
            press = d.get("press")                 # set only where a click competes with a grab
            if (press is None or (event.position() - press).manhattanLength() > _CLICK_SLOP_PX
                    or (d.get("kind") == "cimg" and not self._contact_mode)):
                self._end_vertex_drag()
                event.accept()
                return
            if d.get("kind") == "marker":          # a click ON a marker places nothing: the
                self._cancel_drag()                # host says what it is and how to move it
                self._hint.hide()
                self.marker_clicked.emit(d["i"])
                event.accept()
                return
            self._cancel_drag()                    # it never travelled: a CLICK, not a drag --
            event.accept()                         # a contact on a snip's body (V9), the first
        else:                                      # corner inside a drawn quad (P24)
            press, self._press_pos = self._press_pos, None
            super().mouseReleaseEvent(event)
        if (press is None or event.button() != Qt.MouseButton.LeftButton
                or self._cam is None):
            return
        travel = (event.position() - press).manhattanLength()
        if travel > _CLICK_SLOP_PX:
            return                                 # it was a pan
        self._hint.hide()                          # a click: the pill has been read (P18)
        if self._contact_mode:                     # Rung 2: the raw canvas pixel; the host judges it
            c = self._widget_to_canvas(event.position())
            self.contact_clicked.emit(c.x(), c.y())
            return
        if self._region_mode:                      # Rung 4: four corners build one region
            c = self._widget_to_canvas(event.position())
            h = (self._zone_y(*self._pending_region[-1]) if self._pending_region else 0.0)
            try:
                w = self._px_to_zone_world(c, h)
            except imagefield.ImageFieldError as e:
                self.click_refused.emit(str(e))
                return
            self._pending_region.append((round(w[0], 1), round(w[1], 1)))
            if len(self._pending_region) >= 4:
                quad, self._pending_region = list(self._pending_region), []
                self.region_drawn.emit(quad)       # the host writes + re-feeds set_regions
            self._rebuild()
            return
        if self._select_mode:                      # the Editor's room: a click PICKS -- the floor
            under = self.items(event.position().toPoint())   # itself takes nothing (no placement)
            for it in under:
                mi = self._resolve_data(it, "marker")
                if mi is not None:                 # (an unlocked one arrives through the drag path)
                    self.marker_clicked.emit(int(mi))
                    return
            ri = self._region_under(under)
            if ri is not None:
                self.region_clicked.emit(ri)
            return
        if self._place_mode:                       # Rung 3: the click raycasts the walkmesh
            for it in self.items(event.position().toPoint()):
                mi = self._resolve_data(it, "marker")
                if mi is not None:                 # a locked marker: it pans, but a click on it
                    self.marker_clicked.emit(int(mi))   # places nothing -- the host says why
                    return
            c = self._widget_to_canvas(event.position())
            try:
                hit = imagefield.click_to_surface(self._cam, self._surface_tris,
                                                  (c.x(), c.y()))
            except imagefield.ImageFieldError as e:
                self.click_refused.emit(str(e))
                return
            self.surface_clicked.emit(self._surface_payload(hit))
            return
        try:
            x, z = self.click_to_world(event.position())
        except imagefield.ImageFieldError as e:
            self.click_refused.emit(str(e))
            return
        if self._trace_mode:
            c = self._widget_to_canvas(event.position())
            self._commit_floor(self._trace + [(round(c.x(), 1), round(c.y(), 1))])
            return
        self.floor_clicked.emit(x, z)

    def _menu_target(self, pos):
        """What a right-click at viewport ``pos`` is about, as ``(kind, index)`` -- "pending"
        (a quad mid-draw), "region", "marker" or "vertex" -- or None. ONE resolution for the
        mouse's menu, the Menu key and Delete."""
        under = self.items(pos)
        if self._region_mode:
            if self._pending_region:
                return ("pending", None)
            ri = self._region_under(under, unlocked=True)
            if ri is not None:
                return ("region", ri)
        elif self._place_mode or self._select_mode:
            for it in under:
                mi = self._resolve_data(it, "marker")
                if mi is not None:
                    return ("marker", int(mi))
            ri = self._region_under(under, unlocked=True) if self._select_mode else None
            if ri is not None:                     # the Editor's room: a zone's menu too
                return ("region", ri)
        elif self._trace_mode:
            i = next((v for v in (self._resolve_vertex(it) for it in under) if v is not None),
                     None)
            if i is not None:
                return ("vertex", i)
        return None

    def _region_under(self, under, unlocked=False):
        """The zone a press at these items is about, topmost first -- its corner, its quad, its
        walk-out edge or its label -- or None. ``unlocked``: look past a zone the host locked (it
        has no menu and no Delete), as the menu does."""
        for it in under:
            for tag in ("regionpt", "regionquad", "regionedge", "regionlabel"):
                pay = self._resolve_data(it, tag)
                if pay is None:
                    continue
                ri = pay[0] if tag == "regionpt" else int(pay)
                if unlocked and (self._region_row(ri) or {}).get("locked"):
                    continue                       # no menu, no Delete: look under it
                return ri
        return None

    def contextMenuEvent(self, event):             # noqa: N802 (Qt override)
        kind, i = self._menu_target(event.pos()) or (None, None)
        if kind is None:
            return super().contextMenuEvent(event)
        if kind == "pending":                      # right-click abandons the quad mid-draw
            self._pending_region = []
            self._rebuild()
        elif kind == "region":
            self._region_menu(i, event.globalPos())
        elif kind == "marker":
            m = self._markers[i]
            if not m.get("locked") and (m.get("open") or not m.get("keep")):   # no menu of
                self._marker_menu(i, event.globalPos())    # entries the host only refuses
        else:
            self._vertex_menu(i, event.globalPos())
        event.accept()


class MenuAnswers:
    """★ A CANVAS MENU'S ANSWER BELONGS TO WHAT IT WAS OPENED ON (audit :101) -- the ONE judge every
    host of a :class:`BackdropCanvas` binds (the Place tab and the Trace tab).

    The region and marker menus run their own event loop, then emit a bare INDEX into the host's
    last feed. A host re-fed under the menu -- a Trace reload, another field opened, the project's
    own rows re-read -- took that index as naming another row, or another field's (a Delete chosen
    on door0 deleted the next field's door). Bound to the canvas's ``menu_opening``/``menu_closed``,
    this holds what the menu was opened on -- the row OBJECT ``row_at(kind, i)`` stood for and its
    words ``label_at(kind, i)`` -- and :meth:`lands_at` judges an answer against it: the index it
    lands on, or None, saying through ``say`` what was dropped.

    The row is compared by IDENTITY, so a feed re-derived in place whose index now names another
    row is caught, and so is a reload that rebuilds every row. Nothing else is held: every answer
    these menus give (Delete, a rotate, a target or words, Open in the Editor) acts on that row
    object alone, and a row the canvas offers a menu on always has one (a row with none is
    ``locked``: no menu), so the row is the whole of what the answer is for. (A surface swapped
    under the menu, the field's own rows untouched, used to drop the answer too -- for no reason the
    answer depended on.)

    A host whose rows OUTLIVE a renumber adds ``index_of(kind, row)`` -- where that row is in its
    feed now, or None -- and the answer FOLLOWS its row (the Trace tab: its session's zones are its
    own objects, and what renumbers them under a menu is the project's own rows re-read round them;
    the zone the author chose is still there, at another index). A host without it refuses a
    renumber (the Place tab: its rows are the field file's, and a reorder under the menu is the
    field itself edited elsewhere -- batch 8's fenced choice)."""

    def __init__(self, canvas, *, row_at, label_at, say, index_of=None):
        self._row_at, self._label_at, self._say = row_at, label_at, say
        self._index_of = index_of
        self._open = None                    # (kind, i, row, label) while a menu is open
        canvas.menu_opening.connect(self._opening)
        canvas.menu_closed.connect(self._closed)

    def _opening(self, kind, i):
        self._open = (kind, i, self._row_at(kind, i), self._label_at(kind, i))

    def _closed(self):
        self._open = None

    def lands_at(self, kind, i, done="changed"):
        """The index the answer of the menu open now (``kind``, index ``i``) lands on -- or None,
        having SAID it was dropped, when the row it was opened on is gone. ``i`` itself with no menu
        open (a drag, the Delete key: those answer at once, from the feed on screen) or with the row
        still there; where that row is NOW when the host follows its rows (``index_of``)."""
        m = self._open
        if m is None or m[:2] != (kind, i):
            return i
        _kind, _i, row, label = m
        if self._row_at(kind, i) is row:
            return i
        j = self._index_of(kind, row) if self._index_of is not None and row is not None else None
        if j is not None and self._row_at(kind, j) is row:
            return j
        self._say(f"The field changed while the menu was open — {label or 'that'} was not {done}.")
        return None

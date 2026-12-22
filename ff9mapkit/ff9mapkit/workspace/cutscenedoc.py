"""The Cutscene document — the redesigned authoring surface for a field's ``[[cutscene]]``
dispatch (plan: the Cutscene doc tab, Behavior-tab idiom; review record:
``studies/cutscene-authoring/REVIEW.md``).

Four surfaces inside one doc, all fed by :mod:`.cutscenescan`'s pure projections:

- **The scene rail** (left): every scene of the dispatch — its gate ("plays at beat 100"),
  narration vs cast, step count. The old form edited scene #0 and hid the rest; the rail IS
  the dispatch.
- **The step ladder** (center): steps as 0-based rows in the ladder grammar (the build's own
  lint addresses), parallel beats marked (``‖ with previous``), say lines readable in place.
- **The stage** (below): a top-down chart of the scene's STAGING — markers, the cast's start
  posts, every movement leg chained the way the compiler chains it. Staging verdicts paint
  on the exact leg that stalls (the sweep-jam idiom).
- **The storyboard** (a strip): BEAT-indexed, never a clock — ``say`` blocks on the player,
  so a seconds axis would be fiction (the review's §4 verdict). Scrub beats; the say line
  shows with its final in-game wrapping; the honesty ledger sits on the strip's face.

The instruments column (PROBLEMS live from the open doc + the staging check + Open the .toml)
docks into the shell's inspector while this tab shows — the Behavior contract exactly.

Laws honoured by construction: no I/O at construction or on tab show (the shell feeds the
already-parsed open dict; the ONE disk read is the staging check's walkmesh, user-invoked,
then warm); the canvas is painted, so CALIBRE reaches it via ``set_scale`` and ``retheme``
redraws; edits (the flip commit) go op → ``on_edit(member, label)`` → the shell's checkpoint —
this doc never composes an undo label and never touches a file.
"""

from __future__ import annotations

import functools
import math
import threading

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal, QTimer
from PySide6.QtGui import QPolygonF
from PySide6.QtGui import (
    QBrush, QColor, QCursor, QFont, QFontMetrics, QFontMetricsF, QIcon, QPainter, QPainterPath, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QCompleter, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter, QStackedLayout, QToolButton, QVBoxLayout,
    QWidget,
)

from .. import dialogue as _dlg
from ..editor import forms
from ..editor.theme import derive as _derive
from . import cutscenescan, forms_qt, icons, style, widgets
from .behaviordoc import StageCanvas

#: the keys that Apply a card from anywhere inside it (the main Return and the keypad's Enter)
APPLY_KEYS = ("Ctrl+Return", "Ctrl+Enter")


def apply_on_ctrl_return(card, button):
    """Ctrl+Return anywhere in ``card`` presses ``button`` -- its own Apply, so the key takes the SAME
    guarded path a click does (the step editor's ``_apply_step``, the settings card's ``_apply_settings``)
    and a disabled button stays dead. Scoped to the card (focus inside it), so the step editor and the
    settings card each answer for themselves, and a plain Return still breaks a dialogue line."""
    from PySide6.QtGui import QKeySequence, QShortcut
    for keys in APPLY_KEYS:
        sc = QShortcut(QKeySequence(keys), card)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(button.click)


class CutsceneStage(StageCanvas):
    """The scene's staging as a chart. Subclasses :class:`StageCanvas` for the machinery a
    canvas must never paraphrase — the GC-child law (``_child``), the no-``parentItem()``
    grab resolution, the one-callback-per-drop drag, the label de-collision pass, zoom/fit —
    and overrides only ``_draw`` (+ its own model setters). ``+z`` is UP-screen, the layout
    probe's frame, same as the Behavior stage."""

    def __init__(self, palette, *, scale=100, on_move=None, on_insert=None, on_delete=None):
        super().__init__(palette, scale=scale, on_move=on_move,
                         on_insert=on_insert, on_delete=on_delete)
        self.setAccessibleName("Cutscene stage")
        self.setAccessibleDescription(
            "The scene's staging: the room's walls, markers, the cast's start posts with the way "
            "each faces, other NPCs, solid props and chests as obstacles, "
            "and each actor's movement legs; staging problems paint on the failing leg")
        self._board = None                         # cutscenescan.storyboard dict (or None)
        self._beat = 0
        self._verdict_rows = []                    # cutscenescan.stage_verdicts rows
        self._selected_step = None                 # ladder selection -> the accented leg
        self._fit_zoom = None                      # the zoom the last fit chose
        self._floor = []                           # the room's walls: cutscenescan.floor_edges
        self._facing_preview = None                # the turn being typed: {x, z, face, step}
        # the edit compass in the words the steps use ("turns to face north"): it said "+z back ▲ ·
        # −z front (camera) ▼", the file's axes, on a stage whose rows never name an axis
        self._compass.setText(COMPASS_WORDS)

    # -- the honesty placard ('N movement targets unresolved') is one of the base's placards
    # (StageCanvas._add_placard / _fit_placard -- every screen-fixed stage text that is no name goes through that
    # one mechanism, the empty stage's message too); tests find it in the scene (tests/_stage_hint_oracle.py)

    # -- the re-fit on a pane change (backdrop.BackdropCanvas's rule: only until the author zooms)
    def _fit(self):
        super()._fit()
        self._fit_zoom = self._zoom

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        """The split or the storyboard strip changed the stage's size: re-fit while the stage
        still shows the zoom a fit chose. A zoom the author chose (any other) is never reset."""
        # the zoom pill sat on the routed leg and a name in a short stage: there it gives way (our
        # _hint_wanted) -- and to a drag's chip, which keeps the line while the drag lasts
        # (StageCanvas._update_coords). The base settles it, then re-negotiates the names against it.
        super().resizeEvent(ev)                    # (an empty stage: the base has fitted it already)
        if (not self._empty and self._zoom == self._fit_zoom and not self._fit_pending
                and not self._scene.sceneRect().isEmpty()):
            self._fit()

    def _hint_wanted(self) -> bool:
        return self.viewport().height() >= 6 * self._hint.height()

    def _chip_wanted(self, ch) -> bool:
        """The edit compass, like the zoom hint, gives way on a short stage: at 150% in a small
        window the stage is five lines tall and the line lay across the room it describes
        (snap-caught). The stage key's tooltip says the same thing, at every size."""
        if ch is self._compass and self.viewport().height() < 6 * self._hint.height():
            return False
        return super()._chip_wanted(ch)

    # -- model setters (each ends in one _draw; the host renders, never the reverse) --
    def set_scene(self, model, *, refit=False, handles=None):
        """New staging geometry (``cutscenescan.stage_model``). ``refit`` on a field/scene
        switch only — a same-scene re-render keeps the user's zoom/pan."""
        super().set_model(model, None, refit=refit, handles=handles)

    def set_floor(self, edges):
        """The room's walls (``cutscenescan.floor_edges``; ``[]`` = none known). They are part of the
        stage's bounds, so the room arriving after the scene was drawn re-fits the view -- but only
        while it still shows the zoom a fit chose (resizeEvent's rule: the author's zoom is kept)."""
        edges = list(edges or [])
        if edges == self._floor:
            return
        at_fit = self._zoom == self._fit_zoom and not self._fit_pending
        self._floor = edges
        self._draw()
        if self._empty:
            return                                 # the base fits an empty stage itself
        if at_fit and self.isVisible() and not self._scene.sceneRect().isEmpty():
            self._fit()
        elif self._fit_zoom is None:               # never fitted yet (a hidden tab): the first paint does
            self._fit_pending = True

    def refit_on_show(self):
        """The stage is about to be shown again after a fold. What it frames may have changed
        while it was away, so it fits on its next paint -- unless the author chose the zoom."""
        if self._fit_zoom is None or self._zoom == self._fit_zoom:
            self._fit_pending = True
            self.viewport().update()

    def set_storyboard(self, board, beat=0):
        """Enter/refresh storyboard mode (``None`` leaves it): the chart shows the ACTIVE
        beat — its legs accented, every cast position at end-of-beat, prior legs as a faint
        trail — instead of the whole scene's legs at once."""
        self._board = board
        self._beat = int(beat)
        self._draw()

    def set_verdicts(self, rows):                  # overrides the SweepResult-shaped base
        """Painted staging verdicts (``cutscenescan.stage_verdicts`` rows). Persist across
        redraws until the host replaces them — a redraw must not silently un-say a stall."""
        self._verdict_rows = list(rows or [])
        self._redraw()                             # mid-drag it is OWED, as the base's (never drops a drag)

    def reveal_verdict(self, v):
        """Bring one verdict's stall point (and its label above/right of it) into view from its
        own DOCUMENT point: scrolls only when needed, never zooms -- the author's zoom stays."""
        sx, sy = self._pt(*v["b"])
        self.ensureVisible(sx, sy, 1, 1, 140, 60)

    def set_selected_step(self, idx):
        if idx == self._selected_step:
            return
        self._selected_step = idx
        self._draw()

    def set_facing_preview(self, preview):
        """The turn the step editor holds, before it is applied: ``{x, z, face, step}`` (``step`` =
        the step it will replace, None for a new one), or None. Drawn as the accented tick."""
        if preview == self._facing_preview:
            return
        self._facing_preview = preview
        self._redraw()                             # mid-drag it is owed, as a verdict is

    def _tick(self, x, z, face, color, *, w=1.6, r=5, tag="facing"):
        """Which way somebody at ``(x, z)`` looks: a short arrow out of their dot, screen-fixed like
        the dot (``r`` = the dot's radius at 100%). ``+z`` is up-screen, so north points up."""
        dx, dz = cutscenescan.facing_vector(face)
        ux, uy = dx, -dz
        a, b, head = self._k(r + 2), self._k(r + 11), self._k(4)
        pen = QPen(QColor(color), self._k(w))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        anchor = self._anchor(x, z, tag)
        nx, ny = -uy, ux                           # the arrow head's two barbs
        for x0, y0, x1, y1 in (
                (ux * a, uy * a, ux * b, uy * b),
                (ux * b, uy * b, ux * (b - head) + nx * head * 0.6, uy * (b - head) + ny * head * 0.6),
                (ux * b, uy * b, ux * (b - head) - nx * head * 0.6, uy * (b - head) - ny * head * 0.6)):
            ln = self._child(self._scene.addLine(x0, y0, x1, y1, pen), anchor)
            ln.setAcceptedMouseButtons(Qt.MouseButton.NoButton)   # a press on a tick is a press on the stage
        return anchor

    # -- drawing --
    def _draw_trigger(self, m, cosmetic):
        """A scene that waits for the player, drawn: its zone as a dashed, lightly filled outline named
        for what it waits for ("walk-in zone", "press zone"), or a dashed ring round the NPC a talk to
        whom starts it. The key calls both "starts the scene"."""
        pal, trig = self.pal, m.get("trigger") or {}
        zone = trig.get("zone")
        if zone and len(zone) >= 3:
            poly = QPolygonF([QPointF(*self._pt(x, z)) for x, z in zone])
            fill = QColor(pal["accent"])
            fill.setAlpha(26)
            item = self._scene.addPolygon(poly, cosmetic(pal["accent"], 1.4, dash=[4, 3]), QBrush(fill))
            item.setData(0, "trigger")
            item.setZValue(-0.5)                   # over the walls, under every mark
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)   # a press in it pans, as bare stage
            cx = sum(p[0] for p in zone) / len(zone)  # its name under its front edge: in its middle
            front = min(p[1] for p in zone)            # it sat between the corner handles (100%)
            self._label("press zone" if trig.get("kind") == "press" else "walk-in zone", cx, front,
                        color=pal["accent"], dx=-30, dy=8)
        npc = trig.get("npc")
        if npc:
            at = next(((c["x"], c["z"]) for c in m.get("cast", []) if c["name"] == npc and c.get("placed")),
                      next(((o["x"], o["z"]) for o in m.get("obstacles", []) if o["name"] == npc), None))
            if at is not None:
                anchor = self._anchor(at[0], at[1], "trigger")
                r = self._k(10)
                ring = self._child(self._scene.addEllipse(-r, -r, 2 * r, 2 * r), anchor)
                pen = QPen(QColor(pal["accent"]), self._k(1.4))
                pen.setDashPattern([2, 2])
                ring.setPen(pen)
                anchor.setToolTip(f"Talking to {npc} starts this scene")

    def _pts(self):
        """Every world point the current model/board/verdicts place — the bounds source."""
        m = self._model or {}
        pts = [(mk["x"], mk["z"]) for mk in m.get("markers", [])]
        pts += [(c["x"], c["z"]) for c in m.get("cast", []) if c.get("placed")]
        pts += [(o["x"], o["z"]) for o in m.get("obstacles", [])]
        pts += [(o["x"], o["z"]) for o in m.get("solids", [])]
        if m.get("player"):
            pts.append(m["player"])
        for leg in m.get("legs", []):
            pts += list(leg.get("route") or leg["points"])
        for v in self._verdict_rows:
            pts += [v["a"], v["b"]]
        if self._board:
            for b in self._board.get("beats", []):
                pts += list(b["positions"].values())
        pts += [tuple(p) for p in ((m.get("trigger") or {}).get("zone") or [])]   # a zone is framed too
        for a, b in self._floor:                   # the room is part of what the stage frames
            pts += [a, b]
        return pts

    def _polyline(self, points, pen, tag):
        for a, b in zip(points, points[1:]):
            p0, p1 = self._pt(a[0], a[1]), self._pt(b[0], b[1])
            ln = self._scene.addLine(p0[0], p0[1], p1[0], p1[1], pen)
            ln.setData(0, tag)

    drawn_tags = frozenset()                       # every tag the last draw put on the stage
    on_drawn = None                                # () -> the host's key follows each draw

    def _draw(self):
        self._drawn_rect = None
        self._draw_stage()
        self._drawn_rect = self._scene.sceneRect()  # the room's rect, before the note's band is added
        if self._make_band():                      # the band moved the drawing after the draw placed
            self._decollide_labels()               # its names and hint: judge them where they now stand
        self.drawn_tags = frozenset(it.data(0) for it in self._scene.items() if it.data(0))
        if self.on_drawn is not None:
            self.on_drawn()

    def _draw_stage(self):
        sc, pal = self._scene, self.pal
        self._reset_scene()
        m = self._model
        pts = self._pts()
        if not m or not pts:                      # at its fit, wrapped to the stage (StageCanvas._draw_empty)
            self._draw_empty("Nothing to stage yet — a cast member, a marker, or the player's start "
                             "gives this scene a floor.", (-260, -60, 520, 120))
            return
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        z0, z1 = min(p[1] for p in pts), max(p[1] for p in pts)
        pad = max(120.0, 0.12 * max(x1 - x0, z1 - z0, 1))
        left, top = self._pt(x0 - pad, z1 + pad)
        right, bot = self._pt(x1 + pad, z0 - pad)
        from PySide6.QtCore import QRectF
        sc.setSceneRect(QRectF(left, top, right - left, bot - top))

        def cosmetic(color, w=1.6, dash=None, alpha=None):
            c = QColor(color)
            if alpha is not None:
                c.setAlpha(alpha)
            pen = QPen(c, w)
            pen.setCosmetic(True)                  # legs must survive fit zoom (the atlas's
            if dash:                               # vanishing-ring lesson)
                pen.setDashPattern(dash)
            return pen

        # the room's walls, UNDER everything: one path, thinner than any leg (a leg is 1.6+ and ends
        # in a ring), with no brush -- so it adds no ground a name's ink must be judged against
        if self._floor:
            walls = QPainterPath()
            for a, b in self._floor:
                p0, p1 = self._pt(a[0], a[1]), self._pt(b[0], b[1])
                walls.moveTo(p0[0], p0[1])
                walls.lineTo(p1[0], p1[1])
            room = sc.addPath(walls, cosmetic(pal["muted"], 1.0))
            room.setData(0, "floor")
            room.setZValue(-1)
            room.setAcceptedMouseButtons(Qt.MouseButton.NoButton)   # a press on a wall pans, as bare stage
        cast_names = {c["name"] for c in m.get("cast", [])}
        self._draw_trigger(m, cosmetic)            # what starts a scene that waits: under the marks
        # markers -- the named points a walk can aim at (review B5: they were on no canvas)
        for mk in m.get("markers", []):
            self._marker(mk["x"], mk["z"], pal["muted"], hollow=True, r=4, tag="marker")
            self._label(mk["name"], mk["x"], mk["z"])
        # other NPCs -- the obstacles a walk must clear
        for o in m.get("obstacles", []):
            self._marker(o["x"], o["z"], pal["muted"], r=3, tag="npc")
            self._label(o["name"], o["x"], o["z"])
        # solid props and chests -- obstacles too (hollow: things, not people)
        for o in m.get("solids", []):
            self._marker(o["x"], o["z"], pal["muted"], hollow=True, r=3, tag="solid")
            self._label(o["name"], o["x"], o["z"])
        # the player's start, when the player is not ON stage (the key's word: "player spawn" here
        # and "player's start" in the key were two names for one mark)
        if m.get("player") and "player" not in cast_names:
            px, pz = m["player"]
            self._marker(px, pz, pal["text"], hollow=True, r=5, tag="player")
            self._label("player's start", px, pz)
        board = self._board if (self._board and self._board.get("beats")) else None
        # the cast's START posts: solid in scene mode, hollow origin-ghosts under a storyboard
        for c in m.get("cast", []):
            if not c.get("placed"):
                continue
            self._marker(c["x"], c["z"], pal["accent"], hollow=board is not None,
                         r=5, tag="post")
            if board is None:
                self._label(c["name"], c["x"], c["z"], color=pal["text"], bold=True)
                if c.get("face") is not None:      # the way they stand when the scene starts
                    self._tick(c["x"], c["z"], c["face"], pal["muted"], w=1.3, tag="facing-start")
        if board is None:
            # SCENE mode: every movement leg, chained the way the compiler chains it
            for leg in m.get("legs", []):
                sel = leg["step"] == self._selected_step
                pen = cosmetic(pal["accent"] if sel else pal["muted"],
                               2.2 if sel else 1.6,
                               dash=([2, 3] if leg["kind"] == "teleport" else None))
                # a walk the build sends around something is drawn as that route (the host adds
                # it once the room's floor is read); the storyboard has always drawn it so
                self._polyline(leg.get("route") or leg["points"], pen, "leg")
                tx, tz = leg["points"][-1]
                self._marker(tx, tz, pal["accent"] if sel else pal["muted"],
                             hollow=True, r=3, tag="target")
            # the SELECTED turn, where its actor stands by then -- or the turn the editor holds,
            # which stands in for the step it will replace
            pv = self._facing_preview
            for t in m.get("turns", []):
                if t["step"] == self._selected_step and not (pv and pv.get("step") == t["step"]):
                    self._tick(t["x"], t["z"], t["face"], pal["accent"], w=2.2, tag="facing")
            if pv:
                self._tick(pv["x"], pv["z"], pv["face"], pal["accent"], w=2.2, tag="facing")
        else:
            # STORYBOARD mode: the trail up to the active beat, then the beat itself
            beats = board["beats"]
            k = max(0, min(self._beat, len(beats) - 1))
            for b in beats[:k]:
                for leg in b["legs"]:
                    self._polyline(leg["points"], cosmetic(pal["muted"], 1.0, alpha=90),
                                   "trail")
            for leg in beats[k]["legs"]:
                self._polyline(leg["points"], cosmetic(pal["accent"], 2.0), "beatleg")
            looks = beats[k].get("facing") or {}
            for name, (bx, bz) in beats[k]["positions"].items():
                self._marker(bx, bz, pal["text"], r=5, tag="beatpos")
                self._label(name, bx, bz, color=pal["text"], bold=True)
                if name in looks:                  # the way they look when this moment ends
                    self._tick(bx, bz, looks[name], pal["text"], tag="facing")
        # staging verdicts: the failing leg, at the exact spot (the sweep-jam idiom). The leg and the ring keep
        # the canonical hue (shapes); the words take its text rung (StageCanvas._derived says why).
        for v in self._verdict_rows:
            (ax, az), (bx, bz) = v["a"], v["b"]
            p0, p1 = self._pt(ax, az), self._pt(bx, bz)
            ln = sc.addLine(p0[0], p0[1], p1[0], p1[1], cosmetic(pal["error"], 3.0))
            ln.setData(0, "verdict")
            self._marker(bx, bz, pal["error"], hollow=True, r=4, tag="verdict")
            self._label(f"step {v['step']} stalls here", bx, bz,
                        color=self._derived("error_text"), dy=-28, tip=v["text"])
        # the honesty placard: dropped legs must be SAID, not implied walkable
        if m.get("unresolved"):
            n = m["unresolved"]
            # WHICH steps and 'not drawn' come first: they are what stays when a short stage elides
            # the rest, and "2 movement targets unresolved" sent the author counting rows
            und = m.get("undrawn") or {}
            said = cutscenescan.undrawn_words(und.get("place") or (), und.get("who") or ())
            self._add_placard(said or f"{n} step{'s are' if n != 1 else ' is'} not drawn",
                              left + 8, top + 6, color=self._derived("warn_text"), tag="unresolved",
                              dock=True)
        self._draw_handles()                       # the edit layer, topmost for itemAt
        self._decollide_labels()


# What each mark on the stage means: (shape, palette token, words), most useful first. The SCENE
# set is what CutsceneStage._draw paints with no storyboard; the BOARD set is the storyboard's.
# A mark is drawn here as the stage draws it (same token, same solid / hollow), so the key cannot
# name a colour the stage does not use.
STAGE_KEY = (
    ("dot", "accent", "in the scene"),
    ("smalldot", "muted", "others"),             # (short on purpose: at 150% the header fits
    ("ring", "text", "player's start"),          # about forty characters of key)
    ("smallring", "muted", "a place"),
    ("line", "muted", "a walk"),
    ("arrow", "muted", "facing"),
    ("zone", "accent", "starts the scene"),      # a waiting scene's zone, or the one it waits to hear
    ("grip", "text", "drag to move"),            # (the handle's ink: _draw_handles pens it in text)
)
# which way the stage is turned, in the key's tooltip (the edit compass says it in the room's own
# axes, and gives way on a short stage)
STAGE_TURNED = ("Up is the back of the room; down is the front, the camera's side; "
                "right is east.")
BOARD_KEY = (
    ("dot", "text", "now"),
    ("ring", "accent", "started here"),
    ("line", "accent", "this moment's walk"),
    ("arrow", "text", "facing"),
)
# The problem marks. A walk the staging check finds stalling is a heavy line in the error hue ending
# in a ring (CutsceneStage._draw's verdict loop); while a place is dragged, a heavy ring in warn_text
# marks whatever it is now too close to (StageCanvas._paint_guide). Neither was in the key. The stall
# entry leads the key while the stage shows one (the most useful thing to name); the drag's ring
# follows "drag to move", which it belongs to.
COMPASS_WORDS = "▲ north, the back of the room · ▼ south, toward the camera · ▶ east"
KEY_STALL = ("stall", "error", "stalls here")
KEY_TOO_CLOSE = ("hotring", "warn_text", "too close")
# Which of the stage's items (their data(0) tag) each entry stands for: the key names a mark only while
# the stage draws one. It named all eight over an empty stage, and "too close" with nothing to drag.
KEY_TAGS = {"in the scene": ("post",), "others": ("npc",), "player's start": ("player",),
            "a place": ("marker",), "a walk": ("leg",), "facing": ("facing", "facing-start"),
            "drag to move": ("handle",), "too close": ("handle",), "starts the scene": ("trigger",), "now": ("beatpos",),
            "started here": ("post",), "this moment's walk": ("beatleg",), "stalls here": ("verdict",)}


class StageKey(QWidget):
    """The stage's key: each mark the stage draws, and what it is. It sits on the stage's header
    and takes only the width nobody else wants: an entry that does not fit whole is left out (a
    cut mark would explain nothing), and the tooltip and the accessible description always hold
    every entry in words."""

    def __init__(self, palette, *, scale=100, parent=None):
        super().__init__(parent)
        self.pal = palette
        self._scale = scale
        self._items = STAGE_KEY
        self._note = ""
        self._shown = 0                            # how many entries the last paint had room for
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setAccessibleName("Stage key")
        self._say()

    def set_items(self, items, note=""):
        """``note``: one more line for the tooltip (which way the stage is turned)."""
        if tuple(items) != tuple(self._items) or note != self._note:
            self._items, self._note = tuple(items), note
            self._say()
            self.update()

    def retheme(self, palette):
        self.pal = palette
        self.update()

    def set_scale(self, pct):
        self._scale = pct
        self.updateGeometry()
        self.update()

    def _font(self):
        """The hint tier's size at the text-size dial. Painted text hears no stylesheet, so the size
        is asked of the same table the sheet is built from (at body size the key fitted two of
        its entries at 150%)."""
        f = QFont(self.font())
        f.setPixelSize(style.type_px("type_caption", self._scale))
        return f

    def _say(self):
        words = "; ".join(f"{_KEY_SHAPE_WORDS[shape]}: {text}" for shape, _tok, text in self._items)
        self.setAccessibleDescription(words + (f". {self._note}" if self._note else ""))
        self.setToolTip("\n".join(f"{_KEY_SHAPE_WORDS[shape]} — {text}"
                                  for shape, _tok, text in self._items)
                        + (f"\n\n{self._note}" if self._note else ""))

    def shown(self) -> int:
        """How many entries the last paint drew (a test's and the snap harness's reading)."""
        return self._shown

    def _metrics(self):
        fm = QFontMetrics(self._font())
        em = fm.ascent()
        return fm, em, int(em * 0.35), int(em * 1.2)   # (.., mark-to-words gap, entry-to-entry gap)

    def _widths(self):
        fm, em, gap, between = self._metrics()
        return [int(em * (1.7 if shape in ("line", "arrow", "stall") else 1.0)) + gap + fm.horizontalAdvance(text)
                for shape, _tok, text in self._items], between

    def sizeHint(self):                            # noqa: N802 (Qt override)
        ws, between = self._widths()
        return QSize(sum(ws) + between * max(0, len(ws) - 1), self._metrics()[0].height() + 4)

    def minimumSizeHint(self):                     # noqa: N802 (Qt override)
        return QSize(0, self._metrics()[0].height() + 4)

    def paintEvent(self, _ev):                     # noqa: N802 (Qt override)
        fm, em, gap, between = self._metrics()
        ws, _b = self._widths()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setFont(self._font())
        x, cy, shown = 0, self.height() / 2, 0
        pal = _derive(self.pal)                    # (the drag ring's warn_text is a derived token)
        for (shape, tok, text), w in zip(self._items, ws):
            if x + w > self.width():
                break                              # whole entries only
            color = QColor(pal[tok])
            mw = w - gap - fm.horizontalAdvance(text)
            cx = x + mw / 2
            pen = QPen(color, max(1.2, em * 0.13))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            r = em * (0.22 if shape.startswith("small") else 0.34)
            if shape in ("dot", "smalldot"):
                painter.setBrush(QBrush(color))
                painter.drawEllipse(QPointF(cx, cy), r, r)
            elif shape in ("ring", "smallring", "hotring"):
                if shape == "hotring":             # heavy, as the drag's guide draws it
                    pen.setWidthF(max(1.6, em * 0.16))
                    painter.setPen(pen)
                painter.drawEllipse(QPointF(cx, cy), r, r)
            elif shape == "grip":
                painter.drawRect(QRectF(cx - r, cy - r, 2 * r, 2 * r))
            elif shape == "zone":                  # dashed, as the stage draws a waiting scene's zone
                pen.setDashPattern([2.5, 2])
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawRect(QRectF(cx - r * 1.2, cy - r, 2.4 * r, 2 * r))
            elif shape in ("line", "stall"):       # a leg: the line, and the ring it ends in
                if shape == "stall":               # (a stall's is heavy, as the stage draws it)
                    pen.setWidthF(max(2.4, em * 0.22))
                    painter.setPen(pen)
                end = em * 0.2
                painter.drawLine(QPointF(x + 1, cy), QPointF(x + mw - 2 * end - 1, cy))
                painter.drawEllipse(QPointF(x + mw - end - 1, cy), end, end)
            else:                                  # "arrow": the facing tick
                tip, head = x + mw - 1, em * 0.3
                painter.drawLine(QPointF(x + 1, cy), QPointF(tip, cy))
                painter.drawLine(QPointF(tip, cy), QPointF(tip - head, cy - head * 0.7))
                painter.drawLine(QPointF(tip, cy), QPointF(tip - head, cy + head * 0.7))
            painter.setPen(QColor(self.pal["muted"]))
            painter.drawText(QRectF(x + mw + gap, 0, w, self.height()),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
            x += w + between
            shown += 1
        self._shown = shown
        painter.end()


_KEY_SHAPE_WORDS = {"dot": "a filled dot", "smalldot": "a small grey dot", "ring": "a ring",
                    "smallring": "a small ring", "line": "a line", "arrow": "a short arrow",
                    "grip": "a small square", "stall": "a heavy line and ring",
                    "zone": "a dashed outline",
                    "hotring": "a heavy ring"}


# The scene-settings card's fields: every [[cutscene]] key the forms own EXCEPT the cast, which the
# cast strip above the steps owns (who is in the scene is said and changed in one place). Apply
# manages exactly these keys, so it never touches ``actors``.
SETTINGS_SPEC = [f for f in forms.CUTSCENE_SPEC if f.key != "actors"]
# The Starts choices, in cutscenescan.START_KINDS' order: when the room loads, or a wait for the player.
START_CHOICES = (("load", "when the room loads"), ("talk", "when the player talks to…"),
                 ("walk", "when the player walks into a zone"),
                 ("press", "when the player presses the button in a zone"))


# Every step key the EDITOR owns -- authoritative on Apply (absent = pop, so a cleared speaker
# really clears). Anything else riding a step (dim / window_pos / box / ...) is PRESERVED by
# cutscenescan.update_step -- the old form's extras rule, with the editor owning more keys.
# The text-pacing family here is the message-box vocabulary the compiler ALREADY reads off a
# say/open step (build.py routes the step dict through content.text.dress_window verbatim).
STEP_EDITOR_KEYS = ("actor", "with_prev", "speaker", "tail", "style", "window",
                    "speed", "instant", "duration", "hold", "signal")


# What the value box is FOR, per step kind: the editor reads who / does / this, so the third label
# names the thing being asked for ("To where:") where it used to say "Value:" for all fifteen.
VALUE_LABEL = {
    "say": "Says:", "open": "Says:", "wait": "For how long (frames):",
    "set_flag": "Which flag, and its value:", "close": "Which window:",
    "wait_window": "Which window:", "set_signal": "To what number:",
    "wait_signal": "Until what number:", "walk": "To where:", "path": "Through where:",
    "teleport": "To where:", "animation": "Which animation:", "turn": "To face:",
    "shake": "For how long (frames):", "sound": "Which sound (number):",
    "stand": "Which animation to hold:", "battle": "Which battle (number):",
    "flash": "Lights up over (frames):", "camera": "To look at:", "mechanism": "Which one (its name):",
}
PLACE_STEPS = ("walk", "teleport", "path")       # the kinds whose value is a place (or places)
STAGE_STEPS = PLACE_STEPS + ("turn", "face_player")   # the kinds the stage has something to draw for
# What the Who box says when it is empty, by what the step is: a line may have no speaker, an
# actor step falls to a cast of one, and the rest are done by nobody.
TURN_OTHER = "Another angle (0 to 255)…"       # the direction box's last row: opens the number box
WHO_BLANK = {"text": "leave blank for narration",
             "acts": "leave blank when only one person is in the scene",
             "none": "nobody: this step is not done by a person"}


class _FitBox(QComboBox):
    """A pick box that can be narrower than its longest row. A QComboBox's floor is its widest
    item: the step types' box asked 410 px and the places' 267 at 150%, so the step editor was
    wider than its pane, the pane scrolled sideways and "Who" was cut off (measured). The box
    keeps ``chars`` characters; the LIST still opens as wide as its rows."""

    def __init__(self, chars=12, parent=None):
        super().__init__(parent)
        self.setMinimumContentsLength(chars)       # its MINIMUM: with one set, Qt leaves the items'
        #                                            widths out of it
        # ...and its PREFERRED width too: left at its longest row's, the places' box took that
        # and the typed value beside it was squeezed to its floor (76 px for "1200, -340")
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)

    def showPopup(self):                           # noqa: N802 (Qt override)
        v = self.view()
        v.setMinimumWidth(max(self.width(), v.sizeHintForColumn(0) + 28))
        super().showPopup()


class _GroupedBox(_FitBox):
    """A combo whose list is grouped (rows indented under their group's title) and whose closed box
    shows the chosen row WITHOUT the indent: the list's indent is the list's, and in the box it
    read as a misaligned value beside the fields around it."""

    def paintEvent(self, ev):                      # noqa: N802 (Qt override) -- QComboBox's own, with
        from PySide6.QtWidgets import QStyle, QStyleOptionComboBox, QStylePainter   # the text trimmed
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        opt.currentText = opt.currentText.strip()
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)


class StepEditor(QFrame):
    """The inline step editor (the BranchEditor idiom): kind-swapped value widgets with the
    live wrap preview, the cast combo, ``with_prev``, and the kind-aware extras drawer — the
    pacing/window vocabulary (speaker/tail/style/window/[SPED]/[IMME]/[TIME]/hold/signal) the
    compiler already accepts on a text step and no GUI could write. Apply hands the parsed
    step to the host; nothing here touches the raw dict."""

    def __init__(self, pal, *, on_apply, on_close, pick_anim=None, on_pick_stage=None,
                 wrap_width_fn=None, targets_fn=None, on_turn=None, on_typed=None, on_escape=None):
        super().__init__()
        self.targets_fn = targets_fn               # (actor text) -> [(value, label)] places to name
        self.on_turn = on_turn                     # (): who turns, or which way, changed as typed
        self.on_typed = on_typed                   # (): something the author can see changed
        self.on_escape = on_escape                 # (): Esc with the focus in the editor
        self._cast_names = []                      # the scene's people (the Who row's speaker note)
        self._turn_typing = False                  # a turn's number box is open ("Another angle")
        self._others = []                          # the room's people who are not in this scene
        self._extra_widths = []                    # (drawer field, characters): fit_text_box sizes them
        self.setProperty("role", "card")
        self.pal = pal
        self.on_apply = on_apply
        self.on_close = on_close
        self.pick_anim = pick_anim                 # (current_text) -> picked | None
        self.on_pick_stage = on_pick_stage         # (on) arm/disarm a one-shot canvas click
        self.scene = None                          # the open (scene, step) target; insert_at
        self.step_i = None                         # not None = ADD mode (insert at that row)
        self.insert_at = None
        self._signal_true = False                  # the opened step said signal = true
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.title = widgets.role_label("Step", "cardtitle")
        head.addWidget(self.title)
        head.addStretch(1)
        # The editor HOLDS what is typed until Apply, and nothing said so: the row above went on
        # reading "north" while the box under it read "East", until some other gesture was refused.
        # The mark stands beside Apply from the first change (the host judges: _editor_dirty).
        self.unapplied = widgets.ElideLabel("Not applied yet", min_ch=1)
        self.unapplied.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)   # its
        #                                            words when there is room (an eliding label asks
        #                                            for none by default: it drew as a sliver)
        widgets.set_state(self.unapplied, "warn")
        self.unapplied.setAccessibleName("This step has changes that are not applied")
        self.unapplied.setToolTip("Apply writes them into the step (Ctrl+Return). Close, or Esc "
                                  "twice, drops them.")
        self.unapplied.hide()
        head.addWidget(self.unapplied)
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setToolTip("Write this step into the open document (Ctrl+Return; Ctrl+Z undoes).")
        self.apply_btn.clicked.connect(lambda: self.on_apply())
        head.addWidget(self.apply_btn)
        apply_on_ctrl_return(self, self.apply_btn)
        self.close_btn = close_btn = QPushButton("Close")
        close_btn.setProperty("role", "quiet")
        close_btn.setToolTip("Close this step without applying (Esc).")
        close_btn.clicked.connect(lambda: self.on_close())
        head.addWidget(close_btn)
        from PySide6.QtGui import QKeySequence, QShortcut
        esc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)   # scoped to the card, as Apply's key is
        esc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        esc.activated.connect(lambda: (self.on_escape or self.on_close)())
        hw = QWidget()
        hw.setStyleSheet(widgets.TRANSPARENT)      # a bare QWidget paints the page over the card
        hw.setLayout(head)                         # (BranchEditor's header, the same rule)
        v.addWidget(hw)
        # What the editor has to SAY (a refusal, an Apply error) goes right under the header:
        # the panel is taller than the ladder pane at every text size and the pane keeps its TOP
        # in view, so a note at the bottom was written where nobody could see it (final review).
        self.note = widgets.caption("")
        self.note.setWordWrap(True)
        self.note.hide()                           # no words, no room
        v.addWidget(self.note)
        # WHO, then DOES, then the thing itself: the order the step is said in ("Cid walks to the
        # altar"). The actor used to come last, under the value it decides the meaning of.
        who_does = QGridLayout()                   # label BESIDE its box: two rows, not four -- the
        who_does.setContentsMargins(0, 0, 0, 0)    # value under them must stay above the fold
        who_does.setHorizontalSpacing(8)
        who_does.setVerticalSpacing(6)
        who_does.setColumnStretch(1, 1)
        who_does.addWidget(QLabel("Who:"), 0, 0)
        self.actor = QComboBox()
        self.actor.setEditable(True)               # the cast completes; free text stays legal
        self.actor.setAccessibleName("Cutscene step actor")
        self.actor.lineEdit().setPlaceholderText(WHO_BLANK["text"])
        self.actor.editTextChanged.connect(self._on_actor_text)
        who_does.addWidget(self.actor, 0, 1)
        # somebody of the room who is not in the scene yet: said here, where they are picked
        # (hidden = no row: the value under the grid stays above the fold)
        self.who_note = widgets.role_label("", "caption")
        self.who_note.setWordWrap(True)            # (a sentence: it must not widen the editor)
        self.who_note.hide()
        # a line that prints a cast member's name but is given to nobody: the button gives it to them
        self.who_fix = QPushButton("")
        self.who_fix.setProperty("role", "quiet")
        self.who_fix.hide()
        self.who_fix.clicked.connect(self._give_line)
        self._who_box = QWidget()
        self._who_box.setStyleSheet(widgets.TRANSPARENT)
        wb = QHBoxLayout(self._who_box)
        wb.setContentsMargins(0, 0, 0, 0)
        wb.setSpacing(8)
        wb.addWidget(self.who_note, 1)
        wb.addWidget(self.who_fix, 0, Qt.AlignmentFlag.AlignTop)
        self._who_box.hide()
        who_does.addWidget(self._who_box, 1, 1)
        who_does.addWidget(QLabel("Does:"), 2, 0)
        self.kind = _GroupedBox(14)
        self.kind.setAccessibleName("Cutscene step type")
        # Fifteen types in the order the file format grew them put six kinds of window plumbing
        # between "say" and "walk". Here they stand in the groups an author looks in; a group's
        # title is a row that cannot be picked. Any kind no group names still gets a row.
        grouped = [k for _t, kinds in forms.STEP_GROUPS for k in kinds]
        rest = tuple(k for k in forms.STEP_KIND if k not in grouped)
        for title, kinds in forms.STEP_GROUPS + ((("Other", rest),) if rest else ()):
            self.kind.addItem(title)
            head = self.kind.model().item(self.kind.count() - 1)
            head.setFlags(Qt.ItemFlag.NoItemFlags)             # a heading: not enabled, not selectable
            head.setData("heading", Qt.ItemDataRole.AccessibleDescriptionRole)
            for k in kinds:
                if k in forms.STEP_KIND:
                    self.kind.addItem("    " + forms.STEP_LABEL.get(k, k), k)
        self.kind.setCurrentIndex(self.kind.findData("say"))
        self.kind.currentIndexChanged.connect(self._on_kind)
        who_does.addWidget(self.kind, 2, 1)
        v.addLayout(who_does)
        self.value_label = QLabel("Value:")        # a valueless step (raise / face_player) hides it
        v.addWidget(self.value_label)
        vrow = QHBoxLayout()
        vrow.setContentsMargins(0, 0, 0, 0)
        self.value_line = QLineEdit()
        self.value_line.setAccessibleName("Cutscene step value")
        self.value_line.textChanged.connect(self._on_value_text)
        vrow.addWidget(self.value_line, 1)
        # the names a place step can use, and the eight directions a turn can face: a pick writes
        # the box beside it, which stays free text (coordinates, a raw byte)
        self.choices = _FitBox(10)
        self.choices.setAccessibleName("Pick a place or a direction for this step")
        self.choices.activated.connect(self._on_choice)
        vrow.addWidget(self.choices)
        self.anim_browse = QPushButton("Browse…")  # gesture names are RIG-scoped; nobody memorizes
        self.anim_browse.setAccessibleName("Browse animations this actor's model can play")
        self.anim_browse.setToolTip("Preview the clips this step's actor can play and pick one.")
        self.anim_browse.clicked.connect(self._browse_anim)
        vrow.addWidget(self.anim_browse)
        self.pick_btn = QPushButton("Pick on the stage")
        self.pick_btn.setProperty("role", "quiet")
        self.pick_btn.setAccessibleName("Pick this movement target by clicking the stage")
        self.pick_btn.setToolTip("Click a point on the stage below — it lands here as x, z. "
                                 "Press again to cancel.")
        self.pick_btn.setCheckable(True)           # checked = armed: the next stage press is taken
        self.pick_btn.clicked.connect(lambda on: self.on_pick_stage and self.on_pick_stage(on))
        vrow.addWidget(self.pick_btn)
        v.addLayout(vrow)
        self.value_text = QPlainTextEdit()
        self.value_text.setAccessibleName("Cutscene step dialogue")
        self.value_text.setTabChangesFocus(True)
        self.fit_text_box()                        # in LINES of its live font (and again per dial)
        self.value_text.setToolTip('Multi-line: press Enter for a line break ("\\n" also works). '
                                   "Use [PAGE] for a new window.")
        self.value_text.document().documentLayout().documentSizeChanged.connect(
            lambda _size: self._fit_says())        # the box is as tall as its text (2 to 9 lines)
        v.addWidget(self.value_text)
        self.say_preview = forms_qt._wrap_preview_panel(   # what the BUILD emits, not the raw text
            self.value_text, self._preview_text, wrap_width_fn or (lambda: None),
            fit_lines=self.TEXT_LINES)             # as tall as the lines it shows, as the box above
        for box in self.say_preview.findChildren(QPlainTextEdit):   # read-only: a name, no tab stop
            box.setAccessibleName("In-game wrap preview")
            box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        v.addWidget(self.say_preview)
        self.hint = widgets.caption("")
        v.addWidget(self.hint)
        self.with_prev = QCheckBox("Runs together with the previous step")
        self.with_prev.setAccessibleName("Cutscene step runs together with the previous step")
        v.addWidget(self.with_prev)
        # the kind-aware extras drawer -- text steps get the whole window/pacing family,
        # movement steps just the walk speed; everything blank = absent = byte-identical output
        self.extras = widgets.disclosure("More options")   # (was "Line & pacing extras": the "&"
        #                                            painted as a mnemonic, "Line _pacing extras")
        # A FLOW of small labelled fields, each as wide as what it holds (a name, a number). They
        # were seven full-width boxes in a column, with the engine's tags in their labels: the
        # drawer was taller than the pane, and a typing speed got the width of a paragraph. The
        # tags are in the tooltips now, and a blank box says what blank means.
        flow_host = QWidget()
        flow_host.setStyleSheet(widgets.TRANSPARENT)
        self._extras_flow = widgets.FlowLayout(flow_host, hspacing=14, vspacing=8)
        self._extras_flow.setContentsMargins(0, 0, 0, 0)
        self.extras.content_layout.addWidget(flow_host)
        self._extra_rows = {}                      # key -> (its label, its cell): _on_kind shows / hides
        self._extra_fields = []                    # the fields themselves, in reading order (Tab)

        def _erow(key, label, widget, tip, *, ch=0, blank=""):
            cell = QWidget()
            cell.setStyleSheet(widgets.TRANSPARENT)
            cv = QVBoxLayout(cell)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.setSpacing(2)
            lab = widgets.role_label(label, "caption")
            cv.addWidget(lab)
            cv.addWidget(widget)
            widget.setAccessibleName(f"Cutscene step {key}")
            widget.setToolTip(tip)
            if blank and isinstance(widget, QLineEdit):
                widget.setPlaceholderText(blank)
            if ch:
                self._extra_widths.append((widget, ch))
            self._extras_flow.addWidget(cell)
            self._extra_rows[key] = (lab, cell)
            self._extra_fields.append(widget)
            return widget

        from ..content import text as _wtext       # the window vocabulary: one owner for the names
        self.x_speaker = _erow("speaker", "Speaker name", QLineEdit(),
                               "optional name before the line, e.g. Vivi (or [VIVI])",
                               ch=18, blank="none")
        self.x_speaker.textChanged.connect(self.say_preview.refresh)   # the name line re-wraps
        self.x_speaker.textChanged.connect(lambda _t: self._sync_who_note())   # Who says whose name
        self.x_tail = _erow("tail", "Bubble pointer", QLineEdit(),
                            "which corner the speech bubble's pointer sits at: "
                            + ", ".join(sorted(_wtext.TAIL_CODES)) + ". Blank = the default.",
                            ch=11, blank="default")
        self.x_style = _erow("style", "Window style", QLineEdit(),
                             "the window's look: " + ", ".join(_wtext.STYLE_NAMES)
                             + ", or a raw flags number 0-255. Blank = a speech bubble.",
                             ch=18, blank="bubble")
        for box, names in ((self.x_tail, sorted(_wtext.TAIL_CODES)), (self.x_style, list(_wtext.STYLE_NAMES))):
            comp = QCompleter(names, box)          # the names complete as typed; any text stays legal
            comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            box.setCompleter(comp)
        self.x_window = _erow("window", "Window slot", QLineEdit(),
                              "which of the eight window slots (0-7) the line uses: two lines in "
                              "different slots stay on screen together. Blank = the default.",
                              ch=9, blank="default")
        self.x_speed = _erow("speed", "Typing speed", QLineEdit(),
                             "a line: how fast it types ([SPED=n]) · a walk or route: units per frame",
                             ch=9, blank="default")
        self.x_duration = _erow("duration", "Closes itself after (30 = 1 s)", QLineEdit(),
                                "the window closes itself after this many frames, and the player "
                                "can't dismiss it early ([TIME=n]). 0 lets the player dismiss it again.",
                                ch=9, blank="never")
        self.x_signal = _erow("signal", "Ends a signal wait (+ or a number)", QLineEdit(),
                              "as the line finishes typing, it lets a "
                              f"'{forms.STEP_LABEL['wait_signal']}' step go on: \"+\" adds one to the "
                              "text signal, a number sets it, blank sends none",
                              ch=9, blank="no")
        # the two tick boxes share ONE cell, one over the other: about the height of a label over
        # its field, so the cell sits level with the others wherever the flow puts it
        ticks = QWidget()
        ticks.setStyleSheet(widgets.TRANSPARENT)
        tv = QVBoxLayout(ticks)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(2)
        self.x_instant = QCheckBox("Appears fully drawn")
        self.x_hold = QCheckBox("Stays up until a step closes it")
        for key, box, tip in (
                ("instant", self.x_instant, "no typing: the whole line at once ([IMME]) — what menus "
                                            "and system windows do"),
                ("hold", self.x_hold, "the player can't dismiss it and it never closes itself "
                                      f"([TIME=-1]): close it with a '{forms.STEP_LABEL['close']}' step")):
            box.setAccessibleName(f"Cutscene step {key}")
            box.setToolTip(tip)
            tv.addWidget(box)
            none = QLabel("")                      # (_on_kind shows a row's label only if it has words)
            none.hide()
            self._extra_rows[key] = (none, ticks)
            self._extra_fields.append(box)
        self._extras_flow.addWidget(ticks)
        self.fit_text_box()                        # (the drawer's fields are sized with the text box)
        v.addWidget(self.extras)
        # every field the author can change tells the host (the "not applied" mark)
        self.kind.currentIndexChanged.connect(self._typed)
        self.actor.editTextChanged.connect(self._typed)
        self.value_line.textChanged.connect(self._typed)
        self.value_text.textChanged.connect(self._typed)
        for box in (self.with_prev, self.x_instant, self.x_hold):
            box.toggled.connect(self._typed)
        for key in ("speaker", "tail", "style", "window", "speed", "duration", "signal"):
            getattr(self, f"x_{key}").textChanged.connect(self._typed)

    def _typed(self, *_a):
        if self.on_typed:
            self.on_typed()

    def set_unapplied(self, on):
        """Show (or take away) the mark beside Apply: the editor holds changes the step does not."""
        self.unapplied.setVisible(bool(on))

    def essential_height(self) -> int:
        """How much of the editor has to show for a step to be filled in: its header (Apply), who,
        does, the value and the value's hint. What follows -- runs together, More options -- can
        scroll. Summed from the layout's own hints, so it is right before the first layout too."""
        lay = self.layout()
        h = lay.contentsMargins().top()
        for n in range(lay.count()):
            it = lay.itemAt(n)
            if it.isEmpty():                       # a hidden widget (the note, the other value box)
                continue
            h += it.sizeHint().height() + lay.spacing()
            if it.widget() is self.hint:
                break
        return h

    def tab_chain(self):
        """The editor's keyboard order: who, what they do, the value and its pickers, then Apply
        and Close (built first, in the header, they used to come before every field). Hidden ones
        are skipped by Qt."""
        return [self.actor, self.kind, self.value_line, self.choices, self.anim_browse,
                self.pick_btn, self.value_text, self.with_prev, self.extras.toggle_button,
                *self._extra_fields, self.apply_btn, self.close_btn]

    def say(self, text=""):
        """The editor's one line of words: shown while it has any, gone (no gap) when it has not."""
        self.note.setText(text)
        self.note.setVisible(bool(text))

    # the dialogue box, in LINES of its own font: as tall as its text, from 2 lines to 9. It used
    # to open at five for a one-line sentence, which put the preview and More options below the fold.
    TEXT_LINES = (2, 9)

    def text_box_height(self, lines: int) -> int:
        """The dialogue box's height for ``lines`` lines of its live font, frame and margins in."""
        vt = self.value_text
        return (vt.fontMetrics().lineSpacing() * lines + 2 * vt.frameWidth()
                + 2 * int(vt.document().documentMargin()))

    def _fit_says(self):
        """The dialogue box, as tall as the lines it holds (wrapped ones counted), within TEXT_LINES."""
        vt = self.value_text
        lo, hi = self.TEXT_LINES
        rows = int(vt.document().size().height()) or 1   # (a plain-text document's height is in lines)
        h = self.text_box_height(max(lo, min(hi, rows)))
        if vt.minimumHeight() != h or vt.maximumHeight() != h:
            vt.setFixedHeight(h)

    def fit_text_box(self):
        """Size the dialogue box from its LIVE font. Measured once at construction it kept the
        100% heights at every dial rung -- before the app sheet had even polished it -- so at 150
        its five lines held three (audit :186). The host calls this again on every dial change
        (``CutsceneDoc.set_scale``), and :meth:`showEvent` on the first show, after polish."""
        self.value_text.ensurePolished()
        self._fit_says()
        for w, ch in self._extra_widths:           # the drawer's fields, in characters of their font
            w.ensurePolished()
            w.setFixedWidth(w.fontMetrics().averageCharWidth() * ch + 18)

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        super().showEvent(ev)
        self.fit_text_box()                        # measured AFTER polish (FloorplanDoc's lesson)

    # -- kind plumbing --
    def current_kind(self):
        return self.kind.currentData() or "say"    # (a heading row holds no kind; none can be picked)

    def set_kind(self, k):
        """Show step type ``k`` (the box is grouped: a kind's row is found by its key, never by
        its place in forms.STEP_KIND)."""
        self.kind.setCurrentIndex(max(1, self.kind.findData(k)))

    def _is_text(self):
        return self.current_kind() in forms.TEXT_STEPS

    def _typed_text(self):
        """The dialogue as the step will hold it: a typed backslash-n is a line break."""
        return self.value_text.toPlainText().replace("\\n", "\n")

    def _preview_text(self):
        text = self._typed_text()
        if not text:
            return ""
        sp = self.x_speaker.text().strip() if hasattr(self, "x_speaker") else ""
        return cutscenescan.say_as_built(sp, text)

    def _on_kind(self, _i=0):
        k = self.current_kind()
        if self.pick_btn.isChecked() and self.on_pick_stage:
            self.on_pick_stage(False)              # a new kind / a newly opened step: the armed
        #                                            pick belonged to the old one
        self._turn_typing = False                  # (the number box a turn opened was that turn's)
        self._sync_hint()
        text = self._is_text()
        valueless = forms.STEP_KIND.get(k) == forms.BOOL
        # carry the typed value across the swap (the old form's courtesy)
        if text and self.value_line.text() and not self.value_text.toPlainText():
            self.value_text.setPlainText(self.value_line.text())
        elif not text and self.value_text.toPlainText() and not self.value_line.text():
            self.value_line.setText(self.value_text.toPlainText().replace("\n", "\\n"))
        self.value_text.setVisible(text)
        self.say_preview.setVisible(text)
        self.value_label.setVisible(not valueless)
        self.value_label.setText(VALUE_LABEL.get(k, "Value:"))
        self.actor.lineEdit().setPlaceholderText(
            WHO_BLANK["text" if text else "acts" if k in forms.ACTOR_STEPS else "none"])
        self._fill_choices()
        self._sync_value_boxes()
        self._sync_who_note()                      # (a line's speaker note is the text steps')
        self.anim_browse.setVisible(k == "animation")
        self.pick_btn.setVisible(k in ("walk", "teleport") and self.on_pick_stage is not None)
        self._sync_with_prev()
        # the drawer: text steps get the window/pacing family; movement gets walk speed only
        movement = k in ("walk", "path")
        for key, (lab, w) in self._extra_rows.items():
            show = text if key != "speed" else (text or movement)
            lab.setVisible(show and bool(lab.text()))
            w.setVisible(show)
        self._extra_rows["speed"][0].setText(
            "Typing speed" if text else "Walk speed (units a frame)")
        self._extras_flow.invalidate()             # shown / hidden cells: the flow lays out again
        self.extras.setVisible(text or movement)

    def _fill_choices(self):
        """The picker beside the value: the places a walk / teleport / route can name (the field's
        marks, the other characters, the player -- from the host, for THIS step's actor), or the
        eight directions a turn can face. Row 0 is the box's own label, never a pick."""
        k = self.current_kind()
        box = self.choices
        box.blockSignals(True)
        box.clear()
        if k in PLACE_STEPS:
            rows = self.targets_fn(self.actor.currentText().strip()) if self.targets_fn else []
            box.addItem("Pick a place…" if rows else "No marks or characters to walk to yet")
            for value, label in rows:
                box.addItem(label, value)
            box.setEnabled(bool(rows))
            box.setToolTip(
                ("Add a named place to the route." if k == "path" else
                 "Name a place: a mark, where a character starts, or the player.")
                if rows else
                "This room has no marks and nobody else placed. Type x, z, pick a spot on the "
                "stage, or add a mark on the Editor's room.")
        elif k == "turn":
            box.addItem("Pick a direction…")
            for byte, label in cutscenescan.TURN_CHOICES:
                box.addItem(label, byte)
            box.addItem(TURN_OTHER, "other")
            box.setEnabled(True)
            box.setToolTip("The eight directions, with the game's 0-255 facing number. "
                           f"'{TURN_OTHER.rstrip('…')}' opens a box for any other number.")
        box.setVisible(k in PLACE_STEPS or k == "turn")
        box.blockSignals(False)
        if k == "turn":
            self._sync_turn_choice()

    def _turn_is_named(self) -> bool:
        """The turn's value is one of the eight directions (or nothing yet): the box says it all."""
        typed = self.value_line.text().strip()
        return not typed or cutscenescan.face_byte(typed) in dict(cutscenescan.TURN_CHOICES)

    def _sync_turn_choice(self):
        """A turn's direction box SHOWS the direction the number is, and for one of the eight it
        is the only box: "192" beside "East (192)" was two boxes for one value. Any other number
        shows as the "another angle" row with the number box open beside it."""
        typed = self.value_line.text().strip()
        b = cutscenescan.face_byte(typed)
        i = self.choices.findData(b) if b is not None else -1
        if i < 0 and (typed or self._turn_typing):
            i = self.choices.findData("other")
        self.choices.blockSignals(True)
        self.choices.setCurrentIndex(max(0, i))
        self.choices.blockSignals(False)
        self._sync_value_boxes()

    def _sync_value_boxes(self):
        """Which of the value's boxes show: the dialogue box for a line (``_on_kind``), the one-line
        box for everything else that has a value -- except a turn to one of the eight directions,
        whose direction box is the value (the number box opens for "another angle")."""
        k = self.current_kind()
        valueless = forms.STEP_KIND.get(k) == forms.BOOL
        named = k == "turn" and not self._turn_typing and self._turn_is_named()
        self.value_line.setVisible(not self._is_text() and not valueless and not named)

    def _sync_hint(self):
        """The line under the value: what goes in the box -- and for a wait, what the number typed
        comes to in seconds (the help line only said that 30 is about one)."""
        k = self.current_kind()
        words = forms.STEP_HELP.get(k, "")
        if k == "wait":
            said = cutscenescan.wait_words(self.value_line.text())
            if said:
                words = (f"{said[0].upper()}{said[1:]}. The game runs about "
                         f"{cutscenescan.FRAMES_A_SECOND} frames a second.")
        self.hint.setText(words)

    def _on_value_text(self, _t=""):
        if self.current_kind() == "turn":
            self._sync_turn_choice()
            if self.on_turn:
                self.on_turn()
        elif self.current_kind() == "wait":
            self._sync_hint()

    def _on_actor_text(self, _t=""):
        self._fill_choices()                       # nobody walks to themself
        self._sync_who_note()
        if self.on_turn:
            self.on_turn()

    def _sync_who_note(self):
        """The line under Who: somebody of the room who joins the scene with this step -- or, for a
        line that prints a name but is given to nobody, whose name it is and what that means (the
        row reads "Cid says ..." while this box stood empty)."""
        a = self.actor.currentText().strip()
        if a in self._others:
            words = f"{cutscenescan.cast_label(a)} is not in this scene yet. Apply adds them."
        elif self._is_text() and hasattr(self, "x_speaker"):
            words = cutscenescan.speaker_note(a, self.x_speaker.text(), self._cast_names)
        else:
            words = ""
        self.who_note.setText(words)
        self.who_note.setVisible(bool(words))
        fix = (cutscenescan.speaker_fix(a, self.x_speaker.text(), self._cast_names)
               if words and self._is_text() and hasattr(self, "x_speaker") else "")
        self.who_fix.setText(f"Point it at {cutscenescan.cast_words(fix)}" if fix else "")
        self.who_fix.setAccessibleName(f"Give this line to {cutscenescan.cast_words(fix)}" if fix else "")
        self.who_fix.setVisible(bool(fix))
        self._who_box.setVisible(bool(words))

    def _give_line(self):
        """The Who row's button: the line is given to the cast member whose name it prints."""
        fix = cutscenescan.speaker_fix(self.actor.currentText(), self.x_speaker.text(), self._cast_names)
        if fix:
            self.actor.setEditText(fix)
            self.actor.setFocus()

    def _fill_who(self, cast, others, typed):
        """The Who box's names: the scene's own people, then (under a rule) everyone else of the
        room, who joins the scene when a step is given to them. The typed text is kept."""
        self._others = [str(n) for n in others]
        self._cast_names = [str(n) for n in cast]
        box = self.actor
        box.blockSignals(True)
        box.clear()
        box.addItems([str(n) for n in cast])
        if self._others:
            if box.count():
                box.insertSeparator(box.count())
            for n in self._others:
                box.addItem(n)
                box.setItemData(box.count() - 1, "Not in this scene yet: a step given to them "
                                "adds them to it.", Qt.ItemDataRole.ToolTipRole)
        box.setEditText(typed)
        box.blockSignals(False)
        self._sync_who_note()

    def _on_choice(self, idx):
        data = self.choices.itemData(idx)
        if self.current_kind() == "turn":          # here the box is the value's own reading
            if data == "other":                    # any other number: its box opens, holding the
                self._turn_typing = True           # number so far
                self._sync_turn_choice()
                self.value_line.setFocus()
                self.value_line.selectAll()
            elif data is None:
                self._sync_turn_choice()
            else:
                self._turn_typing = False          # one of the eight: the box says it all
                self.value_line.setText(str(data))
                self._sync_turn_choice()           # (also when the number did not change)
            return
        self.choices.setCurrentIndex(0)            # for a place the box is a door, not a value
        if data is None:
            return
        if self.current_kind() == "path":          # a route grows: "a; b; c"
            have = self.value_line.text().strip().rstrip(";").strip()
            self.value_line.setText(f"{have}; {data}" if have else str(data))
        else:
            self.value_line.setText(str(data))
        self.value_line.setFocus()

    def set_cast(self, cast, others=()):
        """The scene's cast changed under an open editor: offer the new names, keep what is typed."""
        self._fill_who(cast, others, self.actor.currentText())
        self._fill_choices()

    def _sync_with_prev(self):
        k = self.current_kind()
        row = self.insert_at if self.insert_at is not None else (self.step_i or 0)
        ok = k in forms.PARALLEL_STEPS and (row or 0) > 0
        self.with_prev.setEnabled(ok)
        if not ok:
            self.with_prev.setChecked(False)
        self.with_prev.setToolTip(
            "Run this step alongside the one above it (both finish before the next)."
            if ok else
            ("Step 0 has nothing to run with." if (row or 0) == 0 else
             f"Only {', '.join(forms.PARALLEL_STEPS)} can run in parallel."))

    def _browse_anim(self):
        if self.pick_anim:
            val = self.pick_anim(self.actor.currentText().strip(), self.value_line.text())
            if val:
                self.value_line.setText(val)

    # -- open / read --
    def open_step(self, scene, step_i, step, cast, *, insert_at=None, others=()):
        """Load a step (edit mode) or a fresh default (add mode, ``insert_at`` = landing row).
        ``others``: the room's people who are not in the scene (the Who box offers them too)."""
        self.scene, self.step_i, self.insert_at = scene, step_i, insert_at
        step = step or {}
        k = forms.step_key(step) or "say"
        self.set_kind(k)
        val = forms.step_value_text(step)
        if k in forms.TEXT_STEPS:
            self.value_text.setPlainText(step.get(k, ""))
            self.value_line.clear()
        else:
            self.value_line.setText(val)
            self.value_text.clear()
        self._fill_who(cast, others, step.get("actor", ""))
        self.with_prev.setChecked(bool(step.get("with_prev")))
        for key in ("speaker", "tail", "style"):
            getattr(self, f"x_{key}").setText(str(step.get(key, "") or ""))
        for key in ("window", "speed", "duration", "signal"):
            v = step.get(key)
            # signal = true means exactly what "+" means to the build ([INCS]): show it as "+"
            getattr(self, f"x_{key}").setText("" if v is None else "+" if v is True else str(v))
        self._signal_true = step.get("signal") is True   # read_step gives true back, unchanged
        self.x_instant.setChecked(bool(step.get("instant")))
        self.x_hold.setChecked(bool(step.get("hold")))
        self.title.setText(f"Step {step_i} — edit" if insert_at is None
                           else f"New step — lands at row {insert_at}")
        self.say("")
        widgets.set_state(self.note, "")
        self._on_kind()
        # NO self.show() here: on the FIRST edit the editor is still PARENTLESS, and showing a
        # parentless widget makes it a top-level OS window for the instant before set_inset
        # reparents it (playtest-caught flicker -- the phantom-window law, entry side). Only
        # set_inset shows, AFTER seating.

    def typed_state(self) -> dict:
        """What the author can SEE and type, as one comparable value: the kind, the visible
        value box, the actor, and the extras. The dirty test compares two of these, so a step
        opens clean whatever keys it holds that the editor cannot write back."""
        return {"kind": self.kind.currentIndex(),
                "value": (self.value_text.toPlainText() if self._is_text()
                          else self.value_line.text()),
                "actor": self.actor.currentText(), "with_prev": self.with_prev.isChecked(),
                "instant": self.x_instant.isChecked(), "hold": self.x_hold.isChecked(),
                **{k: getattr(self, f"x_{k}").text() for k in
                   ("speaker", "tail", "style", "window", "speed", "duration", "signal")}}

    def read_step(self) -> dict:
        """The step the widgets describe. Raises ValueError with the field named."""
        k = self.current_kind()
        raw = self._typed_text() if self._is_text() else self.value_line.text()
        step = forms.make_step(k, raw)
        a = self.actor.currentText().strip()
        if a:
            step["actor"] = a
        if self.with_prev.isEnabled() and self.with_prev.isChecked():
            step["with_prev"] = True
        text, movement = self._is_text(), k in ("walk", "path")
        if text:
            for key in ("speaker", "tail", "style"):
                s = getattr(self, f"x_{key}").text().strip()
                if s:
                    # an all-digit style is the raw flags BYTE: content.text.resolve_style reads
                    # a string as a style NAME, so "128" must go back as the int 128
                    step[key] = (int(s) if key == "style" and s.isdecimal() and s.isascii()
                                 else s)
            for key in ("window", "speed", "duration", "signal"):
                s = getattr(self, f"x_{key}").text().strip()
                if key == "signal" and s == "+":
                    step[key] = True if self._signal_true else "+"
                    continue
                if s:
                    try:
                        step[key] = int(s)
                    except ValueError:
                        raise ValueError(
                            f'signal must be "+", a whole number, or blank (got {s!r})'
                            if key == "signal" else f"{key} must be a whole number (got {s!r})")
            if self.x_instant.isChecked():
                step["instant"] = True
            if self.x_hold.isChecked():
                step["hold"] = True
        elif movement:
            s = self.x_speed.text().strip()
            if s:
                try:
                    step["speed"] = int(s)
                except ValueError:
                    raise ValueError(f"speed must be a whole number (got {s!r})")
        return step


class _StepRow(QFrame):
    """One ladder card. A QFrame with the card role (widgets.card's shape) plus a click-to-
    select seam — selection drives the stage's accented leg (and, at the flip, the editor).
    A row is a keyboard stop too: Up / Down select the row above / below, Enter edits it."""

    mend = None                                    # the row's _MendButton, when it has one (a class
    #                                                default: Qt sends events before __init__ ends)
    number = None                                  # the row's step number label
    grip = None                                    # the _DragGrip it is dragged by (a list of 2+)

    def __init__(self, on_click=None, on_key=None):
        super().__init__()
        self.setObjectName("cutsceneStep")         # the selected / focused rules are scoped to it
        self.setProperty("role", "card")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._on_click = on_click
        self._on_key = on_key

    # event(): two things are sized from the row itself, on a resize and when a child's own size
    # changed (the fonts arrive after the row is built): the step number's floor, and the mend's
    # shape -- one of three whole shapes, chosen from the row's width and what the rest of the row
    # asks for (never from where the layout put anything). It is below, with the row's keys.

    def _hold_number(self):
        """The step number keeps room for the storyboard's mark in front of it ("▶ 12"). That
        floor used to be measured as the row was built, before the label had its font (the mono
        face arrives with the sheet's polish): 22 px for a 28 px mark at 100%, 32 at 150%. An
        explicit minimum outranks a label's own hint, so a crowded row squeezed the number to it
        and cut it off its mark ("▶" where "▶ 1" belonged). Measured again whenever a child's
        size changes, which a polish is."""
        w = self.number.fontMetrics().horizontalAdvance("▶ 88")
        if self.number.minimumWidth() != w:
            self.number.setMinimumWidth(w)

    def _fit_mend(self):
        lay = self.layout()
        m = lay.contentsMargins()
        rest, shown = m.left() + m.right(), 0
        for k in range(lay.count()):
            it = lay.itemAt(k)
            w = it.widget()
            if w is None or it.isEmpty():          # a stretch asks for nothing; a hidden mark
                continue                           # takes nothing
            shown += 1
            if w is not self.mend:
                rest += w.sizeHint().width()
        self.mend.fit(self.width() - rest - lay.spacing() * max(0, shown - 1))

    def mousePressEvent(self, event):              # noqa: N802 (Qt override)
        if self._on_click:
            self._on_click()
        super().mousePressEvent(event)

    @staticmethod
    def row_key(event):
        """What a key does on a step row, or None: Up / Down select, Enter edits, Delete removes,
        Ctrl+D duplicates, Alt+Up / Alt+Down move the step (the row tools' tooltips say so)."""
        mods = event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        k = event.key()
        plain = {Qt.Key.Key_Up: "up", Qt.Key.Key_Down: "down", Qt.Key.Key_Return: "enter",
                 Qt.Key.Key_Enter: "enter", Qt.Key.Key_Delete: "delete"}
        if mods == Qt.KeyboardModifier.NoModifier:
            return plain.get(k)
        if mods == Qt.KeyboardModifier.AltModifier:
            return {Qt.Key.Key_Up: "move-up", Qt.Key.Key_Down: "move-down"}.get(k)
        if mods == Qt.KeyboardModifier.ControlModifier and k == Qt.Key.Key_D:
            return "dup"
        return None

    def event(self, ev):                           # noqa: D401 -- (the row's keys outrank a window
        if (ev.type() == QEvent.Type.ShortcutOverride and self._on_key   # shortcut on the same key)
                and self.row_key(ev) is not None):
            ev.accept()
            return True
        out = super().event(ev)
        if ev.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            if self.number is not None:
                self._hold_number()
            if self.mend is not None:
                self._fit_mend()
        return out

    def keyPressEvent(self, event):                # noqa: N802 (Qt override)
        key = self.row_key(event)
        if key and self._on_key:
            self._on_key(key)
            event.accept()
            return
        super().keyPressEvent(event)


class _DragGrip(QWidget):
    """The handle a step row is dragged by: six dots at the row's left edge. Pressing it does not
    select the row (a press on the row toggles the selection and rebuilds the list, which would
    take the row away from under the drag); dragging it past the system's start distance starts
    the move. Painted, not a glyph (the no-emoji-glyph law: a braille grip falls back pixelly)."""

    def __init__(self, palette, on_drag):
        super().__init__()
        self.pal = palette
        self._on_drag = on_drag
        self._press = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.setToolTip("Drag to move this step (or Alt+Up / Alt+Down)")
        self.setAccessibleName("Drag to move this step")

    def sizeHint(self):                            # noqa: N802 (Qt override)
        em = self.fontMetrics().ascent()
        return QSize(max(8, int(em * 0.75)), em)

    def minimumSizeHint(self):                     # noqa: N802 (Qt override)
        return self.sizeHint()

    def paintEvent(self, _ev):                     # noqa: N802 (Qt override)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(self.pal["muted"])))
        em = self.fontMetrics().ascent()
        r, step = max(1.0, em * 0.09), em * 0.3
        cx, cy = self.width() / 2, self.height() / 2
        for dx in (-0.5, 0.5):
            for dy in (-1, 0, 1):
                p.drawEllipse(QPointF(cx + dx * step, cy + dy * step), r, r)
        p.end()

    def mousePressEvent(self, event):              # noqa: N802 (Qt override)
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position().toPoint()
            event.accept()                         # (the row under it does not select)
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):               # noqa: N802 (Qt override)
        if (self._press is not None and event.buttons() & Qt.MouseButton.LeftButton
                and (event.position().toPoint() - self._press).manhattanLength()
                >= QApplication.startDragDistance()):
            self._press = None
            self._on_drag()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):            # noqa: N802 (Qt override)
        self._press = None
        super().mouseReleaseEvent(event)


DRAG_MIME = "application/x-dwix-cutscene-step"     # "<ladder id>:<step>" -- a step of THIS list only


class _RowTool(QPushButton):
    """One of a step row's tools, never narrower than its own glyph.

    The sheet's floor for the ``rowtool`` role is a px figure, and a px figure does not hear the
    text dial: at 150% a crowded row squeezed every tool to 32 px and cut the 42 px Duplicate glyph
    into another shape (snap-caught, then measured). The sheet WRITES that floor into the widget
    each time it polishes it -- first shown, reparented into its row, the row into the ladder -- so
    a minimum set once is overwritten, and a size policy alone loses to it. The glyph's own width
    is put back after every polish."""

    def _hold(self):
        w = self.sizeHint().width()
        if self.minimumWidth() != w:
            self.setMinimumWidth(w)

    def event(self, ev):
        out = super().event(ev)
        if ev.type() in (QEvent.Type.Polish, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            self._hold()
        return out


class _MendButton(widgets.ElideButton):
    """A step row's mend ("Add Tam to the scene"), wearing the row's problem mark as its icon. It
    gives way before the row's sentence does: the whole label, then the short word ("Add"), then
    the mark alone -- never a cut word. At 150% the old button's floor was the word, and the
    sentence beside it was squeezed to "t..." (measured: the verb had 38 px, the button 151)."""

    def _elide(self):
        fm = self.fontMetrics()
        w = max(0, self.width() - self._pad())
        text = self._full
        if self.width() and fm.horizontalAdvance(text) > w:
            text = self._short if self._short and fm.horizontalAdvance(self._short) <= w else ""
        QPushButton.setText(self, text)

    def mark_only_width(self) -> int:
        """The narrowest it goes: its icon inside the button's own padding."""
        return self.iconSize().width() + 18

    def fit(self, room: int) -> None:
        """Take the widest of the three shapes that fits in ``room`` px, at exactly its own width.
        Left to the row's layout, the button was shrunk part of the way: too narrow for its word
        and 44 px wider than its mark, width the sentence beside it had been cut to give."""
        fm = QFontMetricsF(self.font())
        full = self.sizeHint().width()
        short = math.ceil(fm.horizontalAdvance(self._short or "")) + self._pad()
        w = full if room >= full else short if self._short and room >= short else self.mark_only_width()
        if self.minimumWidth() != w or self.maximumWidth() != w:
            self.setFixedWidth(w)


# A row tool's tooltip: what it does and the row's key for it (the accessible name stays the bare
# words: a screen reader says the step's number after it)
ROW_TOOL_TIP = {
    "↑": "Move this step up (Alt+Up, or drag the dots at the row's left)",
    "↓": "Move this step down (Alt+Down, or drag the dots at the row's left)",
    "pencil": "Edit this step (Enter; click again to fold)",
    "⧉": "Duplicate this step (Ctrl+D)",
    "✕": "Remove this step (Delete; Ctrl+Z undoes)",
}


class StepLadder(QWidget):
    """The scene's steps as 0-based rows (the build's own lint addresses steps 0-based; a
    surface that counts differently makes every warning a riddle). Rows stay dumb — every
    mutation goes through the host's ``actions`` dict ({} = read-only), which owns the raw
    dict and the shell's undo contract. Selection is a render concern and stays here."""

    def __init__(self, pal, actions=None, on_select=None):
        super().__init__()
        self.pal = pal
        self.actions = actions or {}
        self.on_select = on_select
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(10, 8, 10, 8)
        self._lay.setSpacing(6)
        self._idx_chips = []                       # the storyboard's ▶ beat sweep writes these
        self._selected = None
        self._beat_marks = set()
        self._rows = []                            # the row frames, in step order
        self._follow = None                        # the row a rebuild hands the keyboard focus to
        self._only = None                          # the storyboard in a short pane: only these rows show
        self._compact = False                      # a narrow ladder: Edit and one "more" menu a row
        self._tool_sets = []                       # per row: (the four tools a narrow row folds, its "more")
        self._menu_pick = lambda menu, at: menu.exec(at)   # (a seam: a test picks without a popup)
        self._exec_drag = lambda drag: drag.exec(Qt.DropAction.MoveAction)   # (a seam: the same)
        self._drop_gap = None                      # where a dragged step would land (painted)
        self.setAcceptDrops(True)
        self._stalls = {}                          # step -> the staging check's sentence about it
        self._stall_w = {}                         # step -> (mark, words, the row has a problem)
        self._inset = None                         # THE ACCORDION: one foreign panel unfolded
        #                                            inside the ladder (the step editor under its
        #                                            row / the settings above row 0). The ladder
        #                                            HOSTS it, never owns it -- see set_inset.
        self.setAccessibleName("Cutscene steps")

    # -- the accordion seam (playtest feedback: separate bands cluttered the column) --
    def set_inset(self, widget, at=0):
        """Unfold ONE host-owned panel inside the ladder at layout index ``at`` (row *i*'s
        editor sits at ``i + 1``; the settings card at ``0``). The host re-insets after every
        ``set_rows`` -- the ladder LIFTS the inset there instead of deleting it, because the
        panel (the one StepEditor instance) must outlive every refill."""
        self._lift_inset()
        self._inset = widget
        self._lay.insertWidget(max(0, min(at, self._lay.count() - 1)), widget)
        widget.show()

    def _lift_inset(self):
        """Take the inset OUT without killing it. Hide FIRST, then reparent: a visible widget
        reparented to None is a top-level OS window for an instant (the phantom-window law)."""
        if self._inset is not None:
            self._inset.hide()
            self._inset.setParent(None)
            self._inset = None

    def set_beat_marks(self, idxs):
        """Mark the steps in the storyboard's ACTIVE beat. Shape, not colour: ▶ on the
        index chip (the behavior ladder's own sim idiom)."""
        self._beat_marks = set(idxs or ())
        for i, lab in enumerate(self._idx_chips):
            lab.setText(self._chip_text(i))

    COMPACT_CH = 80                                # a ladder under this many characters wide is narrow

    def _is_narrow(self) -> bool:
        return 0 < self.width() < self.fontMetrics().averageCharWidth() * self.COMPACT_CH

    def resizeEvent(self, ev):                     # noqa: N802 (Qt override)
        """The ladder's own width says which tool set its rows show: all five, or (narrow) Edit and
        a "more" menu. Decided HERE only -- a ladder never laid out keeps the five. Every row holds
        both sets and shows one, so nothing is rebuilt: a rebuild lifts the panel the ladder hosts
        and drops the focus inside it."""
        super().resizeEvent(ev)
        narrow = self._is_narrow()
        if narrow != self._compact:
            self._compact = narrow
            self._show_tool_sets()

    def _show_tool_sets(self):
        for four, more in self._tool_sets:
            for b in four:
                b.setVisible(not self._compact)
            more.setVisible(self._compact)
        for row in self._rows:                     # a row too narrow for its tools is too narrow for
            if row.grip is not None:               # the grip: at 150% it cut "north (128)" to "..."
                row.grip.setVisible(not self._compact)   # (the keys and the menu still move a step)

    def more_actions(self, i, n):
        """What a compact row's "more" menu holds, as ``(text, callback, enabled)`` (a seam: a test
        reads it unshown) -- the four tools the narrow row does not show."""
        act = self.actions
        return [("Move up\tAlt+Up", lambda: act["move"](i, -1), i > 0),
                ("Move down\tAlt+Down", lambda: act["move"](i, +1), i < n - 1),
                ("Duplicate\tCtrl+D", lambda: act["dup"](i), True),
                ("Remove (Ctrl+Z undoes)\tDelete", lambda: act["delete"](i), True)]

    def _show_more(self, button, i, n):
        """The narrow row's menu. The chosen tool runs AFTER the menu has closed, with the focus on
        the button: the edit rebuilds the rows, and the rebuild gives the focus back by the tool
        that held it (so the keyboard stays on the step it just moved)."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu(button)
        run = {}
        for text, cb, enabled in self.more_actions(i, n):
            a = menu.addAction(text)
            a.setEnabled(enabled)
            run[a] = cb
        cb = run.get(self._menu_pick(menu, button.mapToGlobal(button.rect().bottomLeft())))
        if cb is not None:
            button.setFocus(Qt.FocusReason.OtherFocusReason)
            cb()

    # -- dragging a step to another place in the list --
    def _start_drag(self, i):
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag
        if not (0 <= i < len(self._rows)) or "move_to" not in self.actions:
            return
        mime = QMimeData()
        mime.setData(DRAG_MIME, f"{id(self)}:{i}".encode())
        drag = QDrag(self._rows[i])
        drag.setMimeData(mime)
        shot = self._rows[i].grab()
        drag.setPixmap(shot)
        drag.setHotSpot(shot.rect().topLeft() + self._rows[i].mapFromGlobal(QCursor.pos()))
        self._exec_drag(drag)
        self._set_drop_gap(None)

    def _dragged(self, mime):
        """The step a drag carries, when it is a step of THIS list (else None)."""
        if mime is None or not mime.hasFormat(DRAG_MIME):
            return None
        try:
            lid, i = bytes(mime.data(DRAG_MIME)).decode().split(":")
            i = int(i)
        except ValueError:
            return None
        return i if lid == str(id(self)) and 0 <= i < len(self._rows) else None

    def drop_gap(self, y) -> int:
        """The gap a drop at ``y`` lands in: before the first shown row whose middle is below it
        (``len(rows)``: after the last). Rows the storyboard hides are not places to drop."""
        for i, row in enumerate(self._rows):
            if row.isHidden():
                continue
            g = row.geometry()
            if y < g.top() + g.height() / 2:
                return i
        return len(self._rows)

    @staticmethod
    def drop_target(i, gap) -> int:
        """Where step ``i`` ends up when dropped in ``gap``: a gap below it counts the step itself."""
        return gap if gap <= i else gap - 1

    def _set_drop_gap(self, gap):
        if gap != self._drop_gap:
            self._drop_gap = gap
            self.update()

    def dragEnterEvent(self, event):               # noqa: N802 (Qt override)
        if self._dragged(event.mimeData()) is not None:
            event.acceptProposedAction()
            return
        event.ignore()

    def dragMoveEvent(self, event):                # noqa: N802 (Qt override)
        i = self._dragged(event.mimeData())
        if i is None:
            event.ignore()
            return
        gap = self.drop_gap(event.position().y())
        self._set_drop_gap(None if self.drop_target(i, gap) == i else gap)
        event.acceptProposedAction()

    def dragLeaveEvent(self, event):               # noqa: N802 (Qt override)
        self._set_drop_gap(None)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):                    # noqa: N802 (Qt override)
        i = self._dragged(event.mimeData())
        self._set_drop_gap(None)
        if i is None:
            event.ignore()
            return
        j = self.drop_target(i, self.drop_gap(event.position().y()))
        event.acceptProposedAction()
        if j != i:
            self._follow = j                       # the keyboard goes with the step
            self.actions["move_to"](i, j)

    def drop_line_y(self):
        """Where the landing line is drawn, ladder coordinates: in the gap above row ``gap`` (or
        under the last shown row), or None with no drag over the list."""
        gap = self._drop_gap
        if gap is None:
            return None
        shown = [r for r in self._rows if not r.isHidden()]
        if not shown:
            return None
        if gap < len(self._rows) and not self._rows[gap].isHidden():
            return self._rows[gap].geometry().top() - self._lay.spacing() / 2
        return shown[-1].geometry().bottom() + self._lay.spacing() / 2

    def paintEvent(self, ev):                      # noqa: N802 (Qt override)
        super().paintEvent(ev)
        y = self.drop_line_y()
        if y is None:
            return
        p = QPainter(self)
        pen = QPen(QColor(self.pal["accent"]), max(2.0, self.fontMetrics().ascent() * 0.2))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        m = self._lay.contentsMargins()
        p.drawLine(QPointF(m.left(), y), QPointF(self.width() - m.right(), y))
        p.end()

    def set_only(self, idxs):
        """Show only the rows of these steps (None: every row). The storyboard asks for it in a
        pane too short for the whole list and a stage worth watching."""
        self._only = None if idxs is None else set(idxs)
        for i, row in enumerate(self._rows):
            row.setVisible(self._only is None or i in self._only)
        self._lay.invalidate()

    def rows_height(self, idxs=None) -> int:
        """How tall the ladder is with these steps' rows showing (None: every row, whatever
        :meth:`set_only` hides now)."""
        m = self._lay.contentsMargins()
        hs = [r.sizeHint().height() for i, r in enumerate(self._rows) if idxs is None or i in idxs]
        return m.top() + m.bottom() + sum(hs) + self._lay.spacing() * max(0, len(hs) - 1)

    def set_stalls(self, stalls):
        """Say on its ROW that a walk will stall: ``{step: the staging check's sentence}``. In
        place, never a rebuild -- the check lands on its own clock, while the author may be typing
        in the editor this ladder hosts (a rebuild lifts that panel and drops its focus)."""
        self._stalls = dict(stalls or {})
        for i in self._stall_w:
            self._show_stall(i)

    def _show_stall(self, i):
        mark, words, has_problem = self._stall_w[i]
        text = self._stalls.get(i, "")
        show = bool(text) and not has_problem      # ONE thing beside a row's mark: its problem first
        if show:
            words.setText(cutscenescan.stall_short(text))
            words.setToolTip(text)                 # (setText put the short words there)
            words.setAccessibleName(f"this walk will stall: {text}")
            mark.setToolTip(text)
        mark.setVisible(show)
        words.setVisible(show)

    def _chip_text(self, i):
        if i in self._beat_marks:
            return f"▶ {i}"
        if i == self._selected:
            return f"▸ {i}"
        return str(i)

    def _focused(self):
        """``(tool, step)`` of the row tool or row that holds the keyboard focus, or None."""
        fw = QApplication.focusWidget()
        for i, row in enumerate(self._rows):
            if fw is row:
                return ("row", i)
            if fw is not None and row.isAncestorOf(fw) and fw.property("tool"):
                return (fw.property("tool"), i)
        return None

    def _on_row_key(self, i, key):
        if key == "enter":
            if self.actions:
                self.actions["edit"](i)
            return
        n = len(self._rows)
        if key in ("delete", "dup", "move-up", "move-down"):
            if not self.actions:                   # a read-only list: the keys do nothing
                return
            if key == "delete":
                self._follow = max(0, min(i, n - 2))   # the keyboard stays on the list: the next step
                self.actions["delete"](i)
            elif key == "dup":
                self.actions["dup"](i)
            else:                                  # (the move stops at either end by itself)
                self.actions["move"](i, -1 if key == "move-up" else +1)
            return
        step = 1 if key == "down" else -1
        j = i + step
        while 0 <= j < len(self._rows) and self._rows[j].isHidden():
            j += step                              # (the storyboard may show only some rows)
        if 0 <= j < len(self._rows) and self.on_select:
            self._follow = j                       # the rebuild puts the focus on the new row
            if j != self._selected:
                self.on_select(j)
            else:
                self._refocus(("row", j))

    def _refocus(self, had):
        """Give the focus back after a rebuild: the same tool on the step's row (the host may have
        named another row in ``_follow``), or the row itself when that tool is disabled there."""
        tool, i = had
        if self._follow is not None:
            i, self._follow = self._follow, None
        if not self._rows:
            return
        row = self._rows[max(0, min(i, len(self._rows) - 1))]
        row.show()                                 # added rows show on a queued call: now
        target = next((b for b in row.findChildren(QPushButton)
                       if b.property("tool") == tool and b.isEnabled()), row)
        target.setFocus(Qt.FocusReason.OtherFocusReason)

    def set_rows(self, rows, selected=None):
        had = self._focused()                      # a rebuild destroys the focused tool: find it first
        self._selected = selected
        self._idx_chips = []
        self._rows = []
        self._stall_w = {}
        self._tool_sets = []
        self._lift_inset()                         # the accordion panel is LIFTED, never deleted
        while self._lay.count():
            w = self._lay.takeAt(0).widget()
            if w is not None:
                w.hide()                           # HIDE FIRST: reparenting a VISIBLE widget to
                w.setParent(None)                  # None makes it a top-level OS window for the
                w.deleteLater()                    # instant before deleteLater lands -- a reorder
        #                                            sprayed phantom "pythonw" windows (playtest-
        #                                            caught in the behavior ladder; same teardown,
        #                                            copied not paraphrased).
        for row in rows:
            frame = self._row(row, len(rows))
            self._rows.append(frame)
            self._lay.addWidget(frame)
            if self._only is not None and row["idx"] not in self._only:
                frame.hide()
        if had is not None:
            self._refocus(had)
        self._follow = None
        if not rows:
            self._lay.addWidget(widgets.caption(
                "No steps yet — a cutscene is an ordered list of steps: say a line, walk an "
                "actor, wait, open/close windows, set a flag."))
        self._lay.addStretch(1)

    def _row(self, row, n):
        i = row["idx"]
        frame = _StepRow(on_click=(lambda i=i: self.on_select(i)) if self.on_select else None,
                         on_key=lambda key, i=i: self._on_row_key(i, key))
        if "move_to" in self.actions and n > 1:   # a list of one has nowhere to drag to
            frame.grip = _DragGrip(self.pal, lambda i=i: self._start_drag(i))
        frame.setProperty("selected", i == self._selected)   # the visible selection (C24): a
        #                                                       rule, so the storyboard's beat
        #                                                       marks on the chip cannot hide it
        h = QHBoxLayout(frame)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(7)
        if frame.grip is not None:
            h.addWidget(frame.grip)
            frame.grip.setVisible(not self._compact)
        idx = widgets.role_label(self._chip_text(i), "caption")
        idx.setProperty("mono", True)
        frame.number = idx                         # (▶ must not reflow: the row holds its floor)
        h.addWidget(idx)
        self._idx_chips.append(idx)
        # THE ROW READS AS A SENTENCE -- who, does, what ("Cid walks to altar") -- right after its
        # number; the raw key ("walk") is the file's word, not the author's.
        if row["who"]:
            chip = widgets.role_label(row["who"], "chip")
            chip.setProperty("mono", True)
            if row["who_implied"]:
                chip.setToolTip("The only one in this scene, so the step does not have to name them.")
            h.addWidget(chip)
        if row["speaker"]:                         # who TALKS, in the actor's slot: the body face,
            spk = widgets.role_label(               # not the actor's mono, and "as" beside an actor
                ("as " if row["who"] else "") + row["speaker"], "chip")
            spk.setToolTip(f"The name shown on this line: {row['speaker']}")
            h.addWidget(spk)
        # Both halves of the sentence elide, so a row never asks for more width than its number,
        # chips and tools: the "what" gives way first (it takes only what is left over), then the
        # verb, and the tools at the row's end stay on screen (snap-caught at 150%: a narrower
        # ladder scrolled sideways and put Remove out of reach).
        yields = (QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)   # full when there is
        #                                            room, down to a floor (then "...") when not
        # the verb keeps 13 characters ("turns to face"): the notes after it, and a problem row's
        # mend, give way first. The floor is those 13 characters measured, not 13 average glyphs.
        does = widgets.ElideLabel(row["does"], "cardtitle", min_ch=min(len(row["does"]), 13),
                                  exact=True)
        does.setSizePolicy(*yields)
        h.addWidget(does)
        mend = bool(row["problem"] and row["fix_cast"] and "cast" in self.actions)
        if row["what"]:
            det = widgets.ElideLabel(row["what"], min_ch=1)
            if mend:                               # beside a mend the "what" asks for its own
                det.setSizePolicy(*yields)         # width: left to take what is over, it got none
            h.addWidget(det, 1)                    # ("west (64)" at 0 px, the button at 215)
        else:
            h.addStretch(1)
        if row["problem"]:                         # said ON the row it is about, in words; the
            px = icons.text_icon_px(self.font())   # PROBLEMS lane keeps the build's full sentence.
            # ONE thing for the problem, and it yields width before the sentence does: the mend
            # where there is one -- a button that WEARS the mark and shrinks to it -- else the
            # mark and the problem in two or three words. A mark, then a button whose floor was
            # a word, squeezed the sentence to "t..." at 150% (snap-caught, then measured).
            if mend:
                who = cutscenescan.cast_words(row["fix_cast"])   # ("Add the player", not "Add The player")
                fix = _MendButton(f"Add {who}", short="Add")   # the row names the scene: short
                fix.setAccessibleName(f"Add {who} to the scene")
                fix.setIcon(icons.icon("alert-error", self.pal["error"], px))
                fix.setIconSize(QSize(px, px))
                fix.setProperty("role", "quiet")
                fix.setProperty("tool", "cast")
                fix.setMinimumWidth(fix.mark_only_width())
                frame.mend = fix                   # (the row picks its shape: _StepRow._fit_mend)
                fix.setToolTip(f"{row['problem']} Press to put them in this scene (Ctrl+Z undoes).")
                fix.clicked.connect(lambda _=False, nm=row["fix_cast"]: self.actions["cast"](nm))
                h.addWidget(fix)
            else:
                mark = QLabel()                    # (the lane's own mark: a chip takes no tint from
                icons.set_label_icon(mark, "alert-error", self.pal["error"], px)   # its kind)
                mark.setToolTip(row["problem"])
                mark.setProperty("tool", "problem")
                h.addWidget(mark)
                # (the model's own two or three words: who, where, or how it runs)
                bad = widgets.ElideLabel(
                    row.get("problem_short") or cutscenescan.SHORT_OTHER, min_ch=1)
                bad.setSizePolicy(*yields)         # (plain words, as the extras note below: a pill's
                #                                    padding is not in the elide's sum, and it cut)
                bad.setToolTip(row["problem"])
                bad.setAccessibleName(row["problem"])
                h.addWidget(bad)
        # a walk the staging check found stalling says so HERE too: the stage paints the spot, but
        # the stage is folded for most rows and the list of stalls sits in another column
        smark = QLabel()
        icons.set_label_icon(smark, "alert-warn", _derive(self.pal)["warn_text"],
                             icons.text_icon_px(self.font()))
        smark.setProperty("tool", "stall")
        swords = widgets.ElideLabel("", min_ch=1)
        swords.setSizePolicy(*yields)
        h.addWidget(smark)
        h.addWidget(swords)
        self._stall_w[i] = (smark, swords, bool(row["problem"]))
        self._show_stall(i)
        if row["with_prev"]:
            par = widgets.ElideLabel("‖ with previous", min_ch=1)
            par.setSizePolicy(*yields)
            par.setToolTip("Runs together with the step above it (both finish before the next).")
            par.setAccessibleName("runs together with the previous step")
            h.addWidget(par)
        if row["extras"]:                          # a quiet note of what else the step sets,
            ex = widgets.ElideLabel(", ".join(row["extras"]), min_ch=1)   # not a chip that reads
            ex.setSizePolicy(*yields)              # like a button; and it gives way, as the others
            ex.setToolTip("Also set on this step: " + ", ".join(row["extras"])
                          + " (open the step to see them)")
            h.addWidget(ex)
        # the row's tools sit at its END, after the sentence. A right-aligned control inside an
        # h-scrolling row can sit off-screen (the behavior ladder's law): here the only wide part
        # of a row is the eliding "what", so a row asks for no more width than it did with the
        # tools at the left -- it scrolls sideways no sooner than before.
        if self.actions:
            # A NARROW ladder (150% in a small window: 55 characters wide) cannot hold five tools
            # and the sentence: the five took a third of the row and "north (128)" was cut to
            # nothing. There a row shows Edit and one menu that holds the other four. A row is
            # built with BOTH sets and shows one (_show_tool_sets).
            tools = (
                ("↑", "Move this step up", lambda _=False, s=i: self.actions["move"](s, -1)),
                ("↓", "Move this step down", lambda _=False, s=i: self.actions["move"](s, +1)),
                ("pencil", "Edit this step (click again to fold)",
                 lambda _=False, s=i: self.actions["edit"](s)),
                ("⧉", "Duplicate this step", lambda _=False, s=i: self.actions["dup"](s)),
                ("✕", "Remove this step (Ctrl+Z undoes)",
                 lambda _=False, s=i: self.actions["delete"](s)),
                ("more", "Move, duplicate or remove this step", None))
            four, more = [], None
            for glyph, tip, cb in tools:
                if glyph == "pencil":              # SVG, never U+270E (the pixelly-fallback law)
                    btn = _RowTool()
                    btn.setIcon(icons.icon("pencil", self.pal["text"]))
                elif glyph == "more":
                    btn = _RowTool("…")
                    cb = lambda _=False, b=btn, s=i: self._show_more(b, s, n)   # noqa: E731
                else:
                    btn = _RowTool(glyph)
                btn.setProperty("role", "rowtool")
                btn.setProperty("tool", glyph)     # a rebuild gives the focus back by this
                btn.setToolTip(ROW_TOOL_TIP.get(glyph, tip))
                btn.setAccessibleName(f"{tip} — step {i}")
                btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)   # (_RowTool
                #                                    holds the glyph's width under the sheet's floor)
                # nothing to move past: the first row's up and the last row's down are no stop
                btn.setEnabled(not (glyph == "↑" and i == 0 or glyph == "↓" and i == n - 1))
                btn.clicked.connect(cb)
                h.addWidget(btn)
                if glyph == "more":
                    more = btn
                    btn.setVisible(self._compact)
                elif glyph != "pencil":
                    four.append(btn)
                    btn.setVisible(not self._compact)
            self._tool_sets.append((four, more))
        frame.setAccessibleName(
            f"step {i}: " + (f"{row['who']} " if row["who"] else "")
            + (f"as {row['speaker']} " if row["speaker"] else "") + row["does"]
            + (f" {row['what']}" if row["what"] else "")
            + (" (runs together with the previous step)" if row["with_prev"] else "")
            + (f" -- {row['problem']}" if row["problem"] else ""))
        return frame


def _landing_row(old, new, at):
    """Where an ADD editor's landing row ``at`` (an insert index into the ``old`` steps) sits in the
    ``new`` steps of the same scene after a buffer swap (undo / redo): it keeps the rows it sat
    between. The swap changed one stretch -- the rows before it are the common prefix, the rows after
    it the common suffix. A landing row at or before the stretch stays; one at or after it shifts by
    the rows the stretch gained or lost; one inside it clamps to the stretch. The old rule only
    clamped to the end, so an undone line ABOVE the landing row left it one row late (GUI audit)."""
    n = min(len(old), len(new))
    p = next((i for i in range(n) if old[i] != new[i]), n)
    s = 0
    while s < n - p and old[len(old) - 1 - s] == new[len(new) - 1 - s]:
        s += 1
    if at <= p:
        out = at
    elif at >= len(old) - s:
        out = at + len(new) - len(old)
    else:
        out = min(at, len(new) - s)
    return max(0, min(out, len(new)))


def _writes(method):
    """A method that changes the document. On a read-only field (a bundled example) it does nothing:
    its controls are off already, and this is the same rule at every road in -- a key, a menu, a
    drag, a seam -- so no road is left that edits a file Save will refuse to write."""
    @functools.wraps(method)
    def run(self, *args, **kwargs):
        if self._readonly:
            return None
        return method(self, *args, **kwargs)
    return run


class CutsceneDoc(QWidget):
    """The Cutscene tab. The shell feeds it the OPEN field's parsed dict (``show_field``) on
    tab show / tree select — never a file read; the doc's ONE disk touch is the staging
    check's walkmesh (user-invoked, then warm for re-judges — the two-truths split, stated
    on the button)."""

    _stage_done = Signal(object)                   # (gen, StagingResult, verdict_rows, wmesh|None)
    _floor_done = Signal(object)                   # (gen, (member, path), wall edges)
    STAGE_KEEP = 140                               # px AT 100%: the stage's share while a panel
    #                                                opens (_balance_split scales it by the dial)
    PANEL_FLOOR = 120                              # px AT 100%: what an open panel needs to show the
    #                                                row it edits, its header (Apply) and its note.
    #                                                Under what STAGE_KEEP leaves a panel in the panes
    #                                                that fence it (400 px at 150%: 190, i.e. 127 here)

    _readonly = False                              # a bundled example: nothing here may change it

    def __init__(self, pal, *, scale=100, on_edit=None, flag_names_fn=None,
                 pick_anim=None, open_toml=None, pick=None, flag_fn=None, copy_field=None):
        super().__init__()
        self.pal = pal
        self.copy_field = copy_field               # (member) -> the shell copies a read-only field
        #                                            to a folder of the author's and opens the copy
        self._scale = scale
        self.on_edit = on_edit                     # (member, label) -> the shell's checkpoint hook
        self.flag_fn = flag_fn                     # (member, raw, "cutscene", skip) -> a once-flag to
        #                                            write into a NEW scene, or None (the build numbers it)
        self.flag_names_fn = flag_names_fn         # the campaign's [[flag]] table for the mesh load
        self.pick_anim = pick_anim                 # (member, actor, cast, current) -> anim | None
        self.open_toml = open_toml                 # (member) -> open the file in the OS editor
        self.pick = pick                           # the catalog Browse seam for the settings form
        self._member = None
        self._path = None
        self._raw = None
        self._merged_fn = None                     # the scene.toml split: markers/positions can
        #                                            live in the sibling file; STAGING and the
        #                                            board must see the MERGED doc
        self._dirty = False
        self._scene = 0                            # the rail's selected scene (0-based, lint's own)
        self._selected_step = None
        self._ed_block = None                      # the open editor's scene dict and step dict:
        self._ed_step = None                       # found by IDENTITY at Apply, never by index
        self._ed_typed = None                      # the editor's widgets as loaded (the dirty test)
        self._settings_typed = None                # the settings card's values as built (its dirty test)
        self._board = None                         # the storyboard model (when the strip is on)
        self._guide_state = "nofield"
        self._wmesh = None                         # the staging lane's cached walkmesh (per field)
        self._floor_mesh = None                    # the mesh the stage's walls were read from: the
        #                                            setup stage routes its walks on it
        self._last_stage = None                    # the last StagingResult (tests/snaps read it)
        self._problems = []                        # cutscenescan.problem_rows of the doc shown
        self._verdicts = []                        # EVERY scene's verdict rows; the stage paints
        #                                            only the selected scene's (_paint_verdicts)
        self._stage_busy = False
        self._stage_armed = False                  # first EXPLICIT check arms auto re-judges
        self._stage_explicit = False               # the run in flight is the button's, not a re-judge
        self._stage_gen = 0                        # field switch/close drops in-flight results
        self._stage_done.connect(self._finish_stage)
        # the stage's floor lane: the room's walls, read from the SAVED file on a worker the first
        # time a field is SHOWN (never on the GUI thread, never for a hidden tab), then kept until
        # the field changes; a staging check refreshes it from the mesh it just read
        # THE STAGE FOLDS. It is there to place and check movement, and most steps move nobody, so
        # it stands folded to its header and opens when something needs it (_stage_reasons). The
        # author's own press on the header out-ranks that: opened by hand it stays open; closed by
        # hand it stays closed until what it had to show changes.
        self._stage_open = True                    # how the pane stands now (built open)
        self._stage_pin = False                    # the author opened it by hand
        self._stage_dismissed = None               # the reasons the author closed it over
        self._stage_kept = 0                       # the stage's height in a split the author dragged
        self._floor_for = None                     # (member, path) the walls on the stage belong to
        self._floor_busy = None                    # ... and the one a worker is reading now
        self._floor_done.connect(self._finish_floor)
        self._restage_timer = QTimer(self)
        self._restage_timer.setSingleShot(True)
        self._restage_timer.setInterval(500)
        self._restage_timer.timeout.connect(self._restage)
        # the instruments column is NOT a doc pane: the shell docks it into its INSPECTOR
        # while this tab shows (the Behavior contract)
        self.instruments = self._build_instruments()
        # The read-only banner sits ABOVE the page stack, so the "noscene" guide shows it too: its
        # "Add a scene" is an edit like any button on the content page (GUI audit, a protected field).
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        # the banner says it, and its button does it: the sentence told the author to copy the field,
        # and nothing in the app made the copy
        self.ro_bar = QWidget()
        rb = QHBoxLayout(self.ro_bar)
        rb.setContentsMargins(0, 0, 10, 0)
        rb.setSpacing(0)
        self.ro_banner = widgets.notice("", kind="warn")
        self.ro_banner.setContentsMargins(10, 8, 10, 0)   # (its own inset: the mark is set beside it)
        rb.addWidget(self.ro_banner, 1)
        self.copy_btn = QPushButton("Copy to a folder of mine…")
        self.copy_btn.setToolTip("Copy this field's folder to one you pick, and open the copy here, "
                                 "ready to edit.")
        self.copy_btn.clicked.connect(lambda: self.copy_field(self._member) if self.copy_field else None)
        rb.addWidget(self.copy_btn, 0, Qt.AlignmentFlag.AlignBottom)
        self.ro_bar.hide()
        root.addWidget(self.ro_bar)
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
    def _build_guide(self, state, note=""):
        glyph = icons.Glyph("play", self.pal["muted"], 46)
        if state == "noscene":
            return widgets.empty_state(
                "", "This field has no cutscene yet",
                teach=(note + "\n\n" if note else "") + "A cutscene is a list of steps that plays with the player's control "
                      "locked: lines of dialogue, walks, turns, animations, waits. Add the "
                      "people who take part in the row above the steps; a scene with nobody "
                      "in it is narration. A field can hold several scenes, each for its own "
                      "moment of the story: at most one plays each time the field loads.",
                actions=[] if self._readonly else [("Add a scene", self._add_scene)],
                icon_pixmap=glyph)
        return widgets.empty_state(                # "nofield" -- the front door
            "", "Cutscenes for a field",
            teach="Open a campaign or a loose field and select a field in the tree. Its "
                  "scenes, their steps, the stage and the storyboard show here.",
            icon_pixmap=glyph)

    def _show_guide(self, state, note=""):
        if self.settings_btn.isChecked():          # a guide page shows no scene, so the settings card
            self.settings_btn.blockSignals(True)   # has none to apply to: it closes (its scene is gone).
            self.settings_btn.setChecked(False)    # Left checked, its typing read as unapplied with no
            self.settings_btn.blockSignals(False)  # way to reach it, and every field switch, "Add a
            self.settings_card.hide()              # scene" and Undo waited for good (GUI audit review)
        self._guide_state = state
        old = self._guide_page
        self._guide_page = self._build_guide(state, note)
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
        self.head_title = widgets.role_label("Cutscene", "head")
        head.addWidget(self.head_title)
        self.head_sum = widgets.ElideLabel("")     # yields width, never floors the doc minimum
        head.addWidget(self.head_sum, 1)
        outer.addLayout(head)
        split = QSplitter()
        split.setChildrenCollapsible(False)
        # the scene rail: the dispatch, visible at last
        self._rail_col = rail_col = QWidget()
        rv = QVBoxLayout(rail_col)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(4)
        self.rail = QListWidget()
        self.rail.setAccessibleName("Cutscene scenes")
        self.rail.setAccessibleDescription(
            "Every cutscene scene of this field, with when it plays. "
            "At most one plays each time the field loads.")
        # no sideways scroll: a list that scrolls never elides, and cut a row mid-glyph over a
        # permanent scrollbar; elided, the row's tooltip carries the whole line
        self.rail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rail.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.rail.currentRowChanged.connect(self._on_scene_select)
        rv.addWidget(self.rail, 1)
        self.add_scene_btn = QPushButton("＋ Add scene…")
        self.add_scene_btn.setProperty("role", "quiet")
        self.add_scene_btn.setToolTip("Add a scene to this field. Its settings open, to name it and "
                                      "say when it plays.")
        self.add_scene_btn.clicked.connect(self._add_scene)
        rv.addWidget(self.add_scene_btn)
        # what is done TO a scene sits with the scenes: Duplicate and Delete were "⧉ Scene" and
        # "− Scene" in the step bar, between Settings and Storyboard, at the weight of "＋ Step"
        act_row = QWidget()                        # the pair never widens the list: it takes the
        act_row.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)   # width the
        acts = QHBoxLayout(act_row)                # list has, and its buttons elide (snap-caught:
        acts.setContentsMargins(0, 0, 0, 0)        # two full labels side by side widened the rail
        acts.setSpacing(4)                         # and squeezed the steps into a sideways scroll)
        self.dup_scene_btn = widgets.ElideButton("Duplicate")
        self.dup_scene_btn.setProperty("role", "quiet")
        self.dup_scene_btn.setAccessibleName("Duplicate the selected scene")
        self.dup_scene_btn.setToolTip("Copy the selected scene. Its settings open, to give the copy a "
                                      "point in the story of its own.")
        self.dup_scene_btn.clicked.connect(self._dup_scene)
        acts.addWidget(self.dup_scene_btn, 1)
        self.del_scene_btn = widgets.ElideButton("Delete")
        self.del_scene_btn.setProperty("role", "quiet")
        self.del_scene_btn.setAccessibleName("Delete the selected scene")
        self.del_scene_btn.setToolTip("Delete the selected scene only (Ctrl+Z undoes; the file "
                                      "changes on Save, not now).")
        self.del_scene_btn.clicked.connect(self._del_scene)
        acts.addWidget(self.del_scene_btn, 1)
        rv.addWidget(act_row)
        self.rail.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.rail.customContextMenuRequested.connect(self._rail_menu)
        split.addWidget(rail_col)
        # center: the scene bar OUTSIDE the scroll, then ladder over stage
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(4)
        # the scene bar: title + gate LEAD, the five scene buttons TAIL. A SpillRow, because one
        # non-wrapping row floored the whole window (828px at 150% -> 1290 with a field open);
        # the buttons drop to a second line only when the column cannot hold both.
        lead = QWidget()
        lh = QHBoxLayout(lead)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.setSpacing(10)
        self.scene_title = widgets.role_label("—", "cardtitle")
        lh.addWidget(self.scene_title)
        self.scene_gate = widgets.ElideLabel("", min_ch=8)
        lh.addWidget(self.scene_gate, 1)
        tail = QWidget()
        bh = QHBoxLayout(tail)
        bh.setContentsMargins(0, 0, 0, 0)
        bh.setSpacing(10)
        self.add_step_btn = widgets.ElideButton("＋ Step")
        self.add_step_btn.setProperty("role", "quiet")
        self.add_step_btn.setToolTip("Insert a step after the selected row (at the end when "
                                     "nothing is selected).")
        self.add_step_btn.clicked.connect(self._add_step)
        bh.addWidget(self.add_step_btn)
        self.settings_btn = widgets.ElideButton("Settings")
        self.settings_btn.setIcon(icons.icon("pencil", self.pal["text"]))   # SVG, never U+270E
        self.settings_btn.setProperty("role", "quiet")
        self.settings_btn.setCheckable(True)
        self.settings_btn.setToolTip("This scene's name, when it plays, and what it changes "
                                     "when it ends.")
        self.settings_btn.toggled.connect(self._toggle_settings)
        bh.addWidget(self.settings_btn)
        self.board_btn = widgets.ElideButton("▶ Storyboard")
        self.board_btn.setProperty("role", "quiet")
        self.board_btn.setCheckable(True)
        self.board_btn.setToolTip(
            "Step through the scene one moment at a time (the steps that run together) — "
            "positions chain the way the compiler chains "
            "them, the say line shows with its final in-game wrapping.\n"
            "No clock, on purpose: a say waits for the player, so seconds would be fiction.")
        self.board_btn.toggled.connect(self._toggle_board)
        bh.addWidget(self.board_btn)
        self.scene_bar = widgets.SpillRow(lead, tail)
        cl.addWidget(self.scene_bar)
        # the cast strip: WHO is in the scene, said and changed in one place. It was a comma-separated
        # line in Settings, where "player" was a word the author had to know. A FlowLayout, so a
        # large cast wraps to more lines and never floors the column.
        self.cast_strip = QWidget()
        self.cast_strip.setStyleSheet(widgets.TRANSPARENT)
        self.cast_strip.setAccessibleName("Who is in this scene")
        self._cast_flow = widgets.FlowLayout(self.cast_strip, hspacing=8, vspacing=4)
        self._cast_flow.setContentsMargins(10, 0, 10, 2)
        self._cast_key = None                      # what the strip was last built from
        self.cast_add = None                       # the "Add someone" box (rebuilt with the strip)
        cl.addWidget(self.cast_strip)
        # the scene-settings card -- THE ACCORDION (playtest feedback: a separate band per
        # panel cluttered the column): it unfolds INSIDE the ladder above row 0, mutually
        # exclusive with the step editor, and scrolls WITH the ladder (one scrollbar). Built
        # here, parentless until _sync_insets seats it. Apply-committed (a per-keystroke
        # checkpoint would spam undo).
        self.settings_card = widgets.card()
        sc_lay = QVBoxLayout(self.settings_card)
        sc_lay.setContentsMargins(10, 8, 10, 8)
        sc_lay.setSpacing(6)
        sc_head = QHBoxLayout()
        sc_head.addWidget(widgets.role_label("Scene settings", "cardtitle"))
        sc_head.addStretch(1)
        # the step editor's header, the same way: a mark while it holds changes, Apply, Close (the
        # card had no way out but clicking Settings again), and Esc
        self.settings_unapplied = widgets.ElideLabel("Not applied yet", min_ch=1)
        self.settings_unapplied.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        widgets.set_state(self.settings_unapplied, "warn")
        self.settings_unapplied.setAccessibleName("These settings have changes that are not applied")
        self.settings_unapplied.setToolTip("Apply writes them into the scene (Ctrl+Return). Close, or "
                                           "Esc twice, drops them.")
        self.settings_unapplied.hide()
        sc_head.addWidget(self.settings_unapplied)
        self.settings_apply = QPushButton("Apply")
        self.settings_apply.setToolTip("Write these settings into the open document "
                                       "(Ctrl+Return; Ctrl+Z undoes).")
        self.settings_apply.clicked.connect(self._apply_settings)
        sc_head.addWidget(self.settings_apply)
        apply_on_ctrl_return(self.settings_card, self.settings_apply)
        self.settings_close = QPushButton("Close")
        self.settings_close.setProperty("role", "quiet")
        self.settings_close.setToolTip("Close the settings without applying (Esc).")
        self.settings_close.clicked.connect(lambda: self.settings_btn.setChecked(False))
        sc_head.addWidget(self.settings_close)
        from PySide6.QtGui import QKeySequence, QShortcut
        sesc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self.settings_card)   # scoped to the card
        sesc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sesc.activated.connect(self._escape_settings)
        self._settings_esc_asked = False
        schw = QWidget()
        schw.setLayout(sc_head)
        sc_lay.addWidget(schw)
        # how the scene starts: when the room loads, or when it waits for a talk or a zone. A trigger
        # is a nested table the field forms cannot hold, so the card owns these few controls itself
        # (the choice on a row of its own, what it needs on the next: at 150% one row was wider than
        # the pane, and the card scrolled sideways with Apply cut off -- render-caught)
        start = QWidget()
        start.setStyleSheet(widgets.TRANSPARENT)
        st = QHBoxLayout(start)
        st.setContentsMargins(0, 0, 0, 0)
        st.setSpacing(8)
        st.addWidget(QLabel("Starts:"))
        self.start_kind = QComboBox()
        self.start_kind.setMinimumContentsLength(14)   # it may shorten its words, never widen the card
        for kind, words in START_CHOICES:
            self.start_kind.addItem(words, kind)
        self.start_kind.setAccessibleName("When the scene starts")
        self.start_kind.setToolTip("A scene that waits for the player plays when they talk to someone, "
                                   "or walk or press the action button in a floor zone, instead of when "
                                   "the room loads. It still needs its beat and flags to play.")
        st.addWidget(self.start_kind, 1)
        sc_lay.addWidget(start)
        need = QWidget()
        need.setStyleSheet(widgets.TRANSPARENT)
        nd = QHBoxLayout(need)
        nd.setContentsMargins(0, 0, 0, 0)
        nd.setSpacing(8)
        self.start_npc = QComboBox()
        self.start_npc.setAccessibleName("Who the player talks to, to start the scene")
        self.start_npc.setMinimumContentsLength(10)
        nd.addWidget(self.start_npc, 1)
        self.start_bubble = QCheckBox('Show "!" in the zone')
        self.start_bubble.setToolTip('The "!" shows while the player stands in the zone and the scene '
                                     "can play.")
        nd.addWidget(self.start_bubble)
        nd.addStretch(1)
        self._start_need = need
        sc_lay.addWidget(need)
        self.start_note = widgets.caption("")
        self.start_note.setWordWrap(True)
        self.start_note.hide()
        sc_lay.addWidget(self.start_note)
        self.start_kind.currentIndexChanged.connect(self._on_start_changed)
        self.start_npc.currentIndexChanged.connect(self._on_start_changed)
        self.start_bubble.toggled.connect(self._on_start_changed)
        self._on_start_changed()
        self._settings_host = QVBoxLayout()
        self._settings_host.setContentsMargins(0, 0, 0, 0)
        sc_lay.addLayout(self._settings_host)
        self.settings_note = widgets.caption("")
        self.settings_note.setWordWrap(True)
        sc_lay.addWidget(self.settings_note)
        self._settings_getters = None
        self._settings_built = None                # _settings_key() of the form on show
        self.settings_card.hide()
        # the storyboard strip (hidden until ▶ Storyboard)
        self.board_bar = QWidget()
        sv = QVBoxLayout(self.board_bar)
        sv.setContentsMargins(10, 0, 10, 0)
        sv.setSpacing(2)
        srow = QHBoxLayout()
        srow.setSpacing(8)
        for glyph, d, name in (("◀", -1, "Previous moment"), ("▶", +1, "Next moment")):
            b = QPushButton(glyph)                 # text glyphs, the rowtool family's idiom --
            b.setProperty("role", "quiet")         # NOT U+23xx media glyphs (the emoji-face law)
            b.setToolTip(name)
            b.setAccessibleName(name)
            b.clicked.connect(lambda _=False, k=d: self._show_beat(self._beat_pos() + k))
            srow.addWidget(b)
        # Play: one moment after the next, by itself. The board has no clock (a line waits for the
        # player), so the pace is the board's own and says so: long enough to read each line.
        self.board_play = QPushButton("Play")
        self.board_play.setProperty("role", "quiet")
        self.board_play.setCheckable(True)
        self.board_play.setToolTip("Play the moments one after another, slowly enough to read each "
                                   "line. Not the game's timing: in the game a line waits for the "
                                   "player to close it.")
        self.board_play.setAccessibleName("Play the storyboard")
        self.board_play.toggled.connect(self._play_board)
        srow.addWidget(self.board_play)
        self._play_timer = QTimer(self)
        self._play_timer.setSingleShot(True)
        self._play_timer.timeout.connect(self._play_next)
        self.board_slider = QSlider(Qt.Orientation.Horizontal)
        self.board_slider.setAccessibleName("Storyboard moment")   # a slider is a real Tab stop
        self.board_slider.setToolTip("Scrub the scene's moments")
        self.board_slider.valueChanged.connect(self._on_board_scrub)
        self.board_slider.setMinimumWidth(int(120 * self._scale / 100))   # never a sliver
        srow.addWidget(self.board_slider, 1)
        # The counter keeps "moment 12 of 12" whole and lets its note (" · its steps only") go to
        # "..." -- the note is in its tooltip. A plain label demanded the whole line: at 150% it held
        # the strip 705 px wide and took the scene list down to 174 px, its buttons cut to "Du..."
        self.board_pos = widgets.ElideLabel("", "caption", mono=True, min_ch=15, exact=True)
        self.board_pos.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        srow.addWidget(self.board_pos)
        sv.addLayout(srow)
        self.board_say = QLabel("")                # the beat's line, PRE-wrapped by the build's
        self.board_say.setProperty("mono", True)   # own wrapper -- what the FF9 window shows
        self.board_say.setAccessibleName("The say line at this moment")
        self.board_say.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        sv.addWidget(self.board_say)
        self.board_note = widgets.ElideLabel("")   # the honesty ledger's one-line face
        sv.addWidget(self.board_note)
        self.board_bar.hide()
        cl.addWidget(self.board_bar)
        self._vsplit = QSplitter(Qt.Orientation.Vertical)
        self._vsplit.setChildrenCollapsible(False)
        self._ladder_actions = {"move": self._move_step, "edit": self._edit_step,
                                "dup": self._dup_step, "delete": self._del_step,
                                "cast": self._add_cast,   # a row's "Add <name> to the scene"
                                "move_to": self._move_step_to}   # a row dragged to another place
        self.ladder = StepLadder(self.pal, actions=self._ladder_actions,
                                 on_select=self._on_step_select)
        self._lscroll = QScrollArea()
        self._lscroll.setWidgetResizable(True)
        self._lscroll.setWidget(self.ladder)       # h-bar as-needed: denied width must scroll,
        self._lscroll.setFrameShape(QFrame.Shape.NoFrame)   # never clip (the round-13 law)
        self._vsplit.addWidget(self._lscroll)
        # the step editor is the ladder's OTHER accordion panel: it unfolds under its row and
        # scrolls with the list, so the conversation stays visible around the line being
        # written. Parentless until _sync_insets seats it.
        self.editor = StepEditor(
            self.pal, on_apply=self._apply_step, on_close=self._close_editor,
            pick_anim=self._pick_anim_for_step, on_pick_stage=self._arm_stage_pick,
            wrap_width_fn=lambda: cutscenescan.wrap_width(self._merged()),
            targets_fn=self._step_targets, on_turn=self._sync_turn_preview,
            on_typed=self._sync_unapplied, on_escape=self._escape_editor)
        self._esc_asked = False                    # Esc was pressed once on a step with changes
        self.editor.hide()
        self.canvas = CutsceneStage(self.pal, scale=self._scale,
                                    on_move=self._on_stage_move,
                                    on_insert=self._on_stage_insert,
                                    on_delete=self._on_stage_delete)
        self.canvas.on_drawn = self._sync_key      # the key names what the stage has just drawn
        self.stage_pane = QWidget()
        sp = QVBoxLayout(self.stage_pane)
        sp.setContentsMargins(0, 0, 0, 0)
        sp.setSpacing(0)
        self.stage_head = QWidget()
        sh = QHBoxLayout(self.stage_head)
        sh.setContentsMargins(4, 0, 10, 0)
        sh.setSpacing(8)
        self.stage_toggle = QToolButton()          # the disclosure header's own look (▸ / ▾ + title)
        self.stage_toggle.setObjectName("disclosureToggle")
        self.stage_toggle.setCheckable(True)
        self.stage_toggle.setChecked(True)
        self.stage_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stage_toggle.setAccessibleName("Stage")
        self.stage_toggle.setToolTip(
            "Show or hide the stage: the room from above, with everyone's start spot and walks.\n"
            "It opens by itself for a step that moves or turns someone, a pick on the stage, a staging "
            "problem and the storyboard.")
        self.stage_toggle.clicked.connect(self._on_stage_toggle)
        sh.addWidget(self.stage_toggle)
        self.stage_why = widgets.ElideLabel("", min_ch=8)   # why it is shut, said on the header
        sh.addWidget(self.stage_why, 1)
        self.stage_key = StageKey(self.pal, scale=self._scale)   # open: what its marks mean
        sh.addWidget(self.stage_key, 1)
        self.stage_key.hide()
        sp.addWidget(self.stage_head)
        sp.addWidget(self.canvas, 1)
        self._vsplit.addWidget(self.stage_pane)
        self.editor.kind.currentIndexChanged.connect(lambda _i: self._sync_stage())   # say -> walk
        k = self._scale / 100
        self._vsplit.setSizes([int(340 * k), int(280 * k)])
        # _balance_split owns this split from here: the ladder pane takes its content up to half
        # while the author has not dragged the handle (splitterMoved fires only on a drag).
        self._split_chosen = False
        self._dial_moved = False                   # the text dial moved while a panel was open:
        #                                            its guard re-applies on each re-layout (set_scale)
        self._vsplit.splitterMoved.connect(self._split_dragged)
        self._balance_timer = QTimer(self)         # a resize re-balances AFTER the splitter laid
        self._balance_timer.setSingleShot(True)    # itself out (a filter runs before it does)
        self._balance_timer.setInterval(0)
        self._balance_timer.timeout.connect(self._rebalance)
        self._vsplit.installEventFilter(self)
        cl.addWidget(self._vsplit, 1)
        split.addWidget(center)
        split.setStretchFactor(1, 1)
        # under-budget on purpose: an over-budget request lets Qt starve the CENTER pane
        # (the behavior splitter's snap-measured lesson). 200, not the behavior rail's 170:
        # a scene row carries its GATE ("plays at beat 100") and the snap showed it eliding.
        split.setSizes([int(200 * k), int(500 * k)])
        self._hsplit = split
        # The scene list is as wide as what it holds (_fit_rail), until the author drags the handle:
        # 200 px at every text size was a third of the pane at 150% for two short scenes, while the
        # steps beside it cut "north (128)" to "no...".
        self._rail_chosen = False
        split.splitterMoved.connect(self._rail_dragged)
        self._rail_timer = QTimer(self)            # a resize re-fits after the splitter laid itself out
        self._rail_timer.setSingleShot(True)
        self._rail_timer.setInterval(0)
        self._rail_timer.timeout.connect(self._fit_rail)
        split.installEventFilter(self)
        outer.addWidget(split, 1)
        return page

    def _build_instruments(self):
        """The Problems/Staging column (docked into the shell inspector). The host scrolls and
        its h-bar is off, so everything here wraps or scrolls internally."""
        col = QWidget()
        v = QVBoxLayout(col)
        v.setContentsMargins(0, 8, 0, 0)
        v.setSpacing(7)
        v.addWidget(widgets.role_label("PROBLEMS", "subtle"))
        self.problems_lbl = widgets.caption("")
        self.problems_lbl.setWordWrap(True)
        v.addWidget(self.problems_lbl)
        # one ROW per problem, in the author's words, and a row is a door to its scene and step
        # (the staging list below was one already; this lane was a paragraph of the build's
        # sentences that led nowhere). The build's own sentence is the row's tooltip.
        self.problems_list = QListWidget()
        self.problems_list.setAccessibleName("Cutscene problems")
        widgets.wrap_rows(self.problems_list)
        self.problems_list.itemClicked.connect(self._on_problem_item)
        self.problems_list.itemActivated.connect(self._on_problem_item)   # Enter: the keyboard's click
        self.problems_list.installEventFilter(self)   # a font change re-sizes the marks; a new width
        self.problems_list.setVisible(False)          # re-wraps the rows, so the list's height moves
        v.addWidget(self.problems_list)
        v.addWidget(widgets.role_label("STAGING", "subtle"))
        srow = QHBoxLayout()
        srow.setSpacing(8)
        # The two buttons ELIDE: a QPushButton's floor is its whole label, and the docked column
        # took that floor wider than the Inspector at 150% ("Check the stagi", cut at the edge).
        # Their floor is set in _yield_buttons, re-derived from the text-size dial.
        self.stage_btn = widgets.ElideButton("")
        self._stage_label("Check staging")
        self.stage_btn.setToolTip(
            "Walk every cast scene against the field's walkmesh — a blocked leg paints on "
            "the stage at the exact spot, with the build's own sentence. Walkmesh from the "
            "SAVED file; steps from the open document. After the first check, edits "
            "re-judge automatically on the warm mesh.")
        self.stage_btn.clicked.connect(lambda: self.stage_now())
        srow.addWidget(self.stage_btn)
        srow.addStretch(1)
        v.addLayout(srow)
        self.stage_note = widgets.caption("")
        self.stage_note.setWordWrap(True)
        v.addWidget(self.stage_note)
        self.stage_list = QListWidget()
        self.stage_list.setAccessibleName("Cutscene staging problems")
        self.stage_list.setToolTip("Click a problem to select its step and show it on the stage.")
        # the docked inspector is narrow: the build's sentence WRAPS (a sideways-scrolling list
        # showed a stub of it), and a row is a door to its step and its spot on the stage. The
        # wrapping was born here and now lives in widgets.wrap_rows, shared with the Problems list.
        widgets.wrap_rows(self.stage_list)
        self.stage_list.itemClicked.connect(self._on_stage_item)
        self.stage_list.itemActivated.connect(self._on_stage_item)   # Enter: the keyboard's click
        self.stage_list.installEventFilter(self)  # a font change (the dial) re-sizes the rows' marks
        self.stage_list.setVisible(False)
        v.addWidget(self.stage_list, 1)
        self.toml_btn = widgets.ElideButton("Open .toml")
        self.toml_btn.setProperty("role", "quiet")
        self.toml_btn.setToolTip("Open this field's .toml in your editor — every key the "
                                 "forms don't reach is authorable there.")
        self.toml_btn.clicked.connect(self._open_toml)
        v.addWidget(self.toml_btn)
        v.addStretch(0)
        self._yield_buttons()
        return col

    def _yield_buttons(self):
        """The instruments' buttons may shrink (eliding) to a floor that scales with the dial;
        the column then fits whatever width the Inspector gives it."""
        for b in (self.stage_btn, self.toml_btn):
            b.setMinimumWidth(int(72 * self._scale / 100))

    def _stage_label(self, text):
        """Relabel the staging button. ElideButton names itself after its label; this button's
        name says what it checks."""
        self.stage_btn.setText(text)
        self.stage_btn.setAccessibleName("Check that every cutscene walk can reach its target")

    def _open_toml(self):
        if self.open_toml and self._member:
            self.open_toml(self._member)

    # -- shell hooks --
    def crumb_label(self):
        return f"Cutscene — {self._member}" if self._member else "Cutscene"

    def set_scale(self, pct):
        self._scale = pct
        if hasattr(self, "canvas"):
            self.canvas.set_scale(pct)
            self.stage_key.set_scale(pct)
            self.board_slider.setMinimumWidth(int(120 * pct / 100))
            self._rail_timer.start()               # the scene list's rows and buttons at the new font
            self.editor.fit_text_box()             # the dialogue box is in lines of its font
            # the floors are in dial units -- an OPEN panel's guard (the stage keeps STAGE_KEEP at
            # this rung) included: it used to be set when a panel opened and never again, so a
            # dial change left the stage at the old rung's share. The pane re-lays out AFTER
            # this call (the new font reaches its rows first), and a hidden tab only when shown,
            # so the guard re-applies on each re-layout until the author drags the handle
            self._dial_moved = True
            self._balance_split(dial=True)
        self._yield_buttons()

    def _rebalance(self):
        """The balance timer's slot: a re-layout re-balances (after a dial change, a panel's
        guard too -- see :meth:`set_scale`). The pane's height may have changed, so whether the
        stage has room beside an open panel is asked again first."""
        self._sync_stage()
        self._balance_split(dial=self._dial_moved)

    def retheme(self, pal):
        self.pal = pal
        self._sync_stage_icons()                   # the staging rows' marks are palette-tinted
        if hasattr(self, "canvas"):
            self.canvas.retheme(pal)
            self.stage_key.retheme(pal)
            self.ladder.pal = pal
            self.settings_btn.setIcon(icons.icon("pencil", pal["text"]))
            # (the ladder rows' pencil re-tints on the _render below -- rows rebuild)
        if self._stack.currentWidget() is self._guide_page:
            self._show_guide(self._guide_state)    # rebuild: the glyph pixmap is palette-tinted
        elif self._raw is not None and self._member:
            self._render()

    # -- the feed (shell-pushed, in-memory, no file I/O) --
    def show_none(self):
        if self.board_btn.isChecked():
            self.board_btn.setChecked(False)
        if self.settings_btn.isChecked():
            self.settings_btn.setChecked(False)
        self._close_editor()
        self._member = self._path = self._raw = self._merged_fn = None
        self._show_readonly(None)
        self.problems_lbl.setText("")              # the docked column must not keep a dead
        widgets.set_state(self.problems_lbl, "")   # project's report
        self._problems = []
        self.problems_list.clear()
        self.problems_list.setVisible(False)
        self._reset_stage()
        self._show_guide("nofield")

    def show_field(self, member, raw, path=None, *, dirty=False, merged_fn=None,
                   readonly_reason=None):
        """Render the OPEN field's parsed dict — BY REFERENCE, the feed contract (the flip's
        ops mutate exactly the buffer the Editor and Save see). ``merged_fn`` re-merges the
        sibling scene.toml per call, so staging and the board see spatial truth.
        "Same field" is the member AND its file: a copied field or a re-imported fork keeps the
        name, and must not inherit the other file's warm walkmesh or verdict.
        ``readonly_reason``: why Save will not write this file (``editor.model.protected_reason``
        -- a bundled example), said in a banner BEFORE the author edits; None = writable."""
        self._show_readonly(readonly_reason)
        same_field = member == self._member and path == self._path
        if not same_field:
            if self.board_btn.isChecked():
                self.board_btn.setChecked(False)   # another field: the board is void
            if self.settings_btn.isChecked():
                self.settings_btn.setChecked(False)
            self._close_editor()
        elif self.editor.scene is not None:
            # the same field re-fed (undo / redo / reload swap the buffer; the Editor tree edits
            # it in place): the editor follows its own scene and step, or closes if they are gone
            if raw is not self._raw:
                self._rebind_editor(raw)
            loc = self._editor_locate(raw) if self.editor.scene is not None else None
            if loc is None:
                self._close_editor()
            else:
                self._scene, self.editor.scene = loc[0], loc[0]
                if loc[1] is not None:
                    self.editor.step_i = self._selected_step = loc[1]
        self._member, self._raw, self._path = member, raw, path
        self._merged_fn, self._dirty = merged_fn, dirty
        if not cutscenescan.scene_rows(raw):
            if not same_field:
                self._reset_stage()
            self._show_guide("noscene")
            return
        if not same_field:
            self._scene = 0
            self._selected_step = None
            self._reset_stage()
        self._stack.setCurrentWidget(self._content)
        self._render(refit=not same_field)
        self.load_floor()                          # (a hidden tab waits for its showEvent)
        if same_field and self._stage_armed and self._wmesh is not None:
            self._restage_timer.start()            # undo / redo / another tab's edit re-judge too

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        super().showEvent(ev)
        self.load_floor()                          # a field fed while the tab was hidden

    # -- the room's walls on the stage --
    def load_floor(self, *, sync=False):
        """Read the shown field's walls for the stage, once per field (member AND file). Needs a
        saved file -- the walkmesh comes from disk, as the staging check's does. ``sync`` is the
        deterministic test / snap lane; otherwise a worker reads and :meth:`_finish_floor` lands."""
        key = (self._member, self._path)
        if (self._raw is None or self._path is None or key == self._floor_for
                or self._stack.currentWidget() is not self._content):
            return
        if not sync and (key == self._floor_busy or not self.isVisible()):
            return
        flags = self.flag_names_fn() if self.flag_names_fn else None
        gen = self._stage_gen
        if sync:
            self._finish_floor((gen, key, *cutscenescan.load_floor_mesh(self._path, flags)))
            return
        self._floor_busy = key
        threading.Thread(target=self._floor_worker, args=(gen, key, self._path, flags),
                         daemon=True).start()

    def _floor_worker(self, gen, key, path, flags):
        payload = (gen, key, *cutscenescan.load_floor_mesh(path, flags))   # never raises
        try:
            self._floor_done.emit(payload)         # RuntimeError-guarded: the doc may be dead
        except RuntimeError:
            pass

    def _finish_floor(self, payload):
        gen, key, edges = payload[:3]
        if self._floor_busy == key:
            self._floor_busy = None
        if gen != self._stage_gen or key != (self._member, self._path):
            return                                 # another field's room never paints here
        self._floor_for = key                      # a field with no walkmesh is not read again
        self._floor_mesh = payload[3] if len(payload) > 3 else None
        self.canvas.set_floor(edges)
        if self._floor_mesh is not None and self._raw is not None:
            self.canvas.set_scene(self._stage_model(self._merged()),   # the walks, routed on it
                                  handles=self._stage_handles())

    def _stage_model(self, raw):
        """The setup stage's model, with each walk the build would send around something drawn as
        that route (``leg["route"]``; the leg's own ``points`` stay the straight start and target
        the handles and the hit tests use). Routed on the mesh the room's walls came from -- the
        staging check's once it has run -- and left straight until one is read. The floor is the
        saved file's and the steps the open document's: the staging check's same two truths."""
        model = cutscenescan.stage_model(raw, self._scene)
        mesh = self._wmesh if self._wmesh is not None else self._floor_mesh
        if mesh is not None and any(leg["kind"] == "walk" for leg in model["legs"]):
            routes = cutscenescan.routed_walks(raw, self._base_dir(), mesh, self._scene)
            for leg in model["legs"]:
                if leg["kind"] == "walk" and leg["step"] in routes:
                    leg["route"] = routes[leg["step"]]
        return model

    def follow_history(self, member, path, data):
        """Undo / Redo is about to feed ``data`` in place of the buffer this doc shows: select
        the scene the history step touched -- the one it put back (an undone delete, a redone
        add or copy), the one before the one it took away (an undone add or copy, a redone
        delete), or the one whose content it changed. Found from the two buffers themselves, and
        only when they are the same field (member AND file); a field the doc is not showing keeps
        its own selection rules."""
        if self._raw is None or member != self._member or path != self._path:
            return
        k = self._history_scene(data)
        if k != self._scene:
            self._scene, self._selected_step = k, None

    def _history_scene(self, data):
        """The scene :meth:`follow_history` selects for ``data`` (the shown one when no scene changed)."""
        old, new = cutscenescan._blocks(self._raw), cutscenescan._blocks(data)
        n = min(len(old), len(new))
        first = next((i for i in range(n) if old[i] != new[i]), n)
        if len(new) == len(old) and first == n:
            return self._scene                     # no scene changed: keep the selection
        k = first if len(new) >= len(old) else first - 1
        return max(0, min(k, len(new) - 1))

    # -- the shell's questions: before a field switch, a project switch, a close or an undo, the
    #    shell asks this doc about the typing Apply has not committed (GUI audit: it never asked) --
    def has_unsaved(self) -> bool:
        """Typing the field does not hold yet: the step editor's or the scene-settings card's."""
        return self._editor_dirty() or self._settings_dirty()

    def unsaved_what(self) -> str:
        """What holds that typing, in the words a question to the author uses ("" = nothing)."""
        if self._editor_dirty():
            return "the open step"
        return "the scene settings" if self._settings_dirty() else ""

    def shown_field(self):
        """``(member, path)`` of the field shown -- the member AND its file, show_field's identity."""
        return self._member, self._path

    def say_unsaved(self):
        """Say, in the panel holding the typing, why a gesture elsewhere was refused."""
        if not self._editor_refuses():
            self._settings_refuses()

    def drops_unsaved(self, member, path, data, *, follows=True) -> bool:
        """Would the shell's history step -- ``data`` restored into ``(member, path)`` -- throw the
        unapplied typing away? Another field's always would (the shell selects that field to show the
        step). This field's would when the step editor cannot be found again in ``data``, or the
        settings card would be rebuilt (the scene the step lands on, or the values it shows, moved).
        ``follows``: the shell calls :meth:`follow_history` for this step (a Cutscene-tab edit's), so
        the card lands on the scene the step touched; otherwise it stays on the scene it shows."""
        if not self.has_unsaved():
            return False
        if member != self._member or path != self._path:
            return True
        if self._editor_dirty():
            return self._rebind_find(data) is None
        if follows:
            k = self._history_scene(data)
        else:                                      # _render's clamp: the scene shown, or the last one
            k = max(0, min(self._scene, len(forms.all_blocks((data or {}).get("cutscene"))) - 1))
        try:
            key = self._settings_key(data, k)
        except ValueError:                         # the scene it lands on holds a value no form box can
            return True                            # show: the card could not be rebuilt -- refuse, say why
        return key is None or key != self._settings_built

    def _show_readonly(self, reason):
        """A bundled example opened here: say so, offer the copy, and turn every editing control off
        (they used to stay live, so an author could make twenty edits Save then refused)."""
        can_copy = bool(reason) and self.copy_field is not None
        text = widgets.protected_words(reason, copy_button=can_copy) if reason else ""
        self.ro_banner.setText(text)
        self.ro_banner.setAccessibleName(text)
        self.ro_banner.setVisible(bool(reason))
        self.copy_btn.setVisible(can_copy)
        self.ro_bar.setVisible(bool(reason))
        ro = bool(reason)
        if ro and self.settings_btn.isChecked():
            self.settings_btn.setChecked(False)
        if ro:
            self._close_editor()
        bs = (self.add_step_btn, self.settings_btn, self.add_scene_btn, self.dup_scene_btn,
              self.del_scene_btn)
        if ro and not self._readonly:              # going read-only: keep their own words to put back
            self._rw_tips = [b.toolTip() for b in bs]
        for b, tip in zip(bs, getattr(self, "_rw_tips", [None] * len(bs))):
            b.setEnabled(not ro)
            if ro:
                b.setToolTip("This field is read-only: copy it to a folder of your own to edit it.")
            elif tip is not None:
                b.setToolTip(tip)
        self._readonly = ro
        self.ladder.actions = {} if ro else self._ladder_actions   # rows with no tools, keys or grips
        #                                            (the cast strip's key carries it: it rebuilds)

    def _merged(self) -> dict:
        return self._merged_fn() if self._merged_fn else (self._raw or {})

    def _base_dir(self):
        return self._path.parent if self._path is not None else "."

    # -- render --
    def _render(self, *, refit=False):
        raw = self._merged()
        rows = cutscenescan.scene_rows(raw)
        if not rows:
            self._show_guide("noscene")
            return
        self._scene = max(0, min(self._scene, len(rows) - 1))
        self.head_title.setText(self._member or "Cutscene")
        n = len(rows)
        self.head_sum.setText(
            f"{n} scenes · at most one plays each time the field loads" if n > 1 else "1 scene")
        # what is wrong, FIRST: the scene list, the steps' rows and the PROBLEMS list all say it
        self._problems = cutscenescan.problem_rows(
            raw, self.flag_names_fn() if self.flag_names_fn else None)
        self.rail.blockSignals(True)
        self.rail.clear()
        for r in rows:
            kind = "narration" if r["narration"] else f"cast {len(r['cast'])}"
            steps = f"{r['steps']} step{'s' if r['steps'] != 1 else ''}"
            # What tells scenes apart FIRST and SHORT, on two lines that each elide right: the
            # rail has room for about 13 characters a line at 125%, and the gate's sentence
            # ("plays at beat 100") lost its number there. The header and the tooltip keep it.
            # A NAMED scene leads with its name (the author's own word for it), and its gate moves
            # to the second line in place of the cast count, which the row above the steps shows.
            # An unnamed scene with a beat leads with the PLACE in the story ("#3 · Ice Cavern"), its
            # beat's number second: scenes were told apart only by numbers.
            gate = "any time" if r["gate_short"] == "always" else r["gate_short"].removeprefix("plays at ")
            if r["name"]:
                text = f"#{r['idx']} · {r['name']}\n{gate} · {steps}"
            elif r["place"]:
                text = f"#{r['idx']} · {r['place']}\n{gate} · {steps}"
            else:
                text = f"#{r['idx']} · {gate}\n{steps} · {kind}"
            if r["start"]:                         # a scene that waits says for what, where its line
                head, _tail = text.split("\n")    # said "any time" (the gate stays in the tooltip)
                text = f"{head}\n{r['start']} · {steps}"
            self.rail.addItem(text)
            it = self.rail.item(self.rail.count() - 1)
            tip = (f"{r['label']} · {steps}\n{kind} · {r['when']}"
                   + (f"\nname: {r['name']}" if r["name"] else "")
                   + (("\ncast: " + ", ".join(r["cast"])) if r["cast"] else ""))
            it.setData(self._RAIL_TIP, tip)
            it.setToolTip(tip)
        self._mark_rail()
        self.rail.setCurrentRow(self._scene)
        self.rail.blockSignals(False)
        self._fit_rail()                           # its rows changed: so may what it needs
        r = rows[self._scene]
        self.scene_title.setText(r["label"] + (f" · {r['name']}" if r["name"] else ""))
        self.scene_gate.setText(r["when"])         # who is in it: the cast strip, right below
        self._render_cast(raw)
        lrows = cutscenescan.ladder_rows(raw, self._scene, self._problems)
        if self._selected_step is not None and self._selected_step >= len(lrows):
            self._selected_step = None
        self.ladder.set_rows(lrows, selected=self._selected_step)
        handles = self._stage_handles()
        self.canvas.set_guides(self._stage_guides(handles))
        self.canvas.set_edit(bool(handles))
        self.canvas.set_selected_step(self._selected_step)
        self._paint_verdicts()                     # a scene switch re-filters the rows
        self.canvas.set_scene(self._stage_model(raw), refit=refit, handles=handles)
        if self.settings_btn.isChecked() and self._settings_key() != self._settings_built:
            self._fill_settings()                  # isChecked, not isVisible (a never-shown test
        #                                            window lies). Only when what the form shows
        #                                            really changed: a rebuild throws away typing.
        self._sync_insets()
        self._balance_timer.start()                # the ladder's content just changed; its
        #                                            new rows count once they are shown (queued)
        self._fill_problems(len(rows))
        if self.board_btn.isChecked():
            self._refresh_board()

    _RAIL_TIP = Qt.ItemDataRole.UserRole + 3       # a scene row's own tooltip, before its marks' line
    NO_PROBLEMS = "No problems in the steps or settings."

    def _fill_problems(self, n_scenes):
        """The PROBLEMS lane from ``self._problems``: a count that says the rows are doors, then
        one row each -- where it is, then the plain sentence."""
        lst = self.problems_list
        lst.clear()
        for p in self._problems:
            lead = cutscenescan.problem_lead(p, n_scenes)
            # WHERE and WHAT, and no more: the column is a hand wide, and three sentences a row
            # made two problems fill it. What to do is one hover away, and on the step's own row.
            it = self._stage_item((f"{lead}: " if lead else "") + p["what"],
                                  {"scenes": p["scenes"], "step": p["step"]}, "error", lst=lst)
            it.setToolTip(p["plain"] + ("\nClick to go there." if p["scenes"] else "")
                          + f"\n\nThe build says: {p['text']}")
        n = len(self._problems)
        if n:
            self.problems_lbl.setText(f"{n} problem{'s' if n != 1 else ''} — click one to go to it.")
            widgets.set_state(self.problems_lbl, "error")
        else:
            self.problems_lbl.setText(self.NO_PROBLEMS)
            widgets.set_state(self.problems_lbl, "")
        lst.setVisible(n > 0)
        self._fit_problems()

    def _fit_problems(self):
        """The PROBLEMS list is as tall as its rows (they wrap, so that moves with the column's
        width), up to a cap: it sits above the staging lane and must not push it off the column."""
        lst = getattr(self, "problems_list", None)
        try:                                       # the queued call can outlive the list: closing
            if lst is None or not lst.count():     # the window deleted it, and asking it anything
                return                             # raised (render-caught: the count, one line
            rows = widgets.wrapped_rows_height(lst)   # above the old guard)
        except RuntimeError:
            return
        cap = lst.fontMetrics().lineSpacing() * 24
        # a scrollbar only when the cap cuts the rows: one that came and went with the wrap took
        # width from the rows, which re-wrapped taller, which brought it back (snap-caught)
        lst.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded if rows > cap
                                       else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        want = min(rows, cap) + 2 * lst.frameWidth() + 2
        if lst.minimumHeight() != want or lst.maximumHeight() != want:
            lst.setFixedHeight(want)

    def problem_texts(self) -> list:
        """The build's own sentence behind each PROBLEMS row, in order (what a row's tooltip holds)."""
        return [p["text"] for p in self._problems]

    def _on_problem_item(self, item):
        """A PROBLEMS row is a door: show its scene, select its step and bring that row into view.
        A pair of scenes that clash opens the one that is not showing."""
        where = item.data(Qt.ItemDataRole.UserRole)
        if not where or not where.get("scenes") or self._raw is None:
            return
        scenes = where["scenes"]
        k = next((s for s in scenes if s != self._scene), scenes[0])
        if len(scenes) == 1 or self._scene not in scenes:
            k = scenes[0]
        if k != self._scene:
            self.rail.setCurrentRow(k)             # the rail's own path (a dirty editor refuses)
            if self._scene != k:
                return
        step = where.get("step")
        if step is not None and 0 <= step < len(self._steps()):
            if step != self._selected_step:
                self._on_step_select(step)
            self._sync_stage()                     # a walk's row opens the stage, as a click on it does
            self._reveal_selected_row()

    def _mark_rail(self):
        """Mark the scenes that have something wrong, in the scene list itself: a problem's mark,
        or (with no problem) the staging check's. Every row then carries an icon -- a blank one on
        a fine scene -- so the scenes' first letters stay in one column."""
        bad, stalled = {}, {}
        for p in self._problems:
            for k in p["scenes"]:
                bad[k] = bad.get(k, 0) + 1
        for v in self._verdicts:
            if v.get("scene") is not None:
                stalled[v["scene"]] = stalled.get(v["scene"], 0) + 1
        ink = _derive(self.pal)
        px = icons.text_icon_px(self.rail.font())
        self.rail.setIconSize(QSize(px, px))
        blank = QPixmap(px, px)
        blank.fill(Qt.GlobalColor.transparent)
        for k in range(self.rail.count()):
            it = self.rail.item(k)
            nb, ns = bad.get(k, 0), stalled.get(k, 0)
            said = []
            if nb:
                said.append(f"{nb} problem{'s' if nb != 1 else ''}")
            if ns:
                said.append(f"{ns} walk{'s' if ns != 1 else ''} that will stall")
            if not (bad or stalled):
                it.setIcon(QIcon())
            elif nb:
                it.setIcon(icons.icon("alert-error", ink["error_text"], px, selected=ink["error_text"]))
            elif ns:
                it.setIcon(icons.icon("alert-warn", ink["warn_text"], px, selected=ink["warn_text"]))
            else:
                it.setIcon(QIcon(blank))
            it.setData(Qt.ItemDataRole.AccessibleDescriptionRole, " and ".join(said))
            tip = it.data(self._RAIL_TIP) or ""
            it.setToolTip(tip + ("\n" + " · ".join(said) if said else ""))

    def _on_scene_select(self, row):
        if row < 0 or row == self._scene:
            return
        if self._refuses():                        # the rail must not show a scene it did not open
            self.rail.blockSignals(True)
            self.rail.setCurrentRow(self._scene)
            self.rail.blockSignals(False)
            return
        self._close_editor()                       # the editor's (scene, step) target is stale
        self._scene = row
        self._selected_step = None
        self._render()
        if self._stage_armed and self._wmesh is not None:
            self._restage_timer.start()            # scene switch re-judges on the warm mesh

    def _on_step_select(self, i):
        self._selected_step = None if i == self._selected_step else i
        raw = self._merged()
        self.ladder.set_rows(cutscenescan.ladder_rows(raw, self._scene, self._problems),
                             selected=self._selected_step)
        if self.board_btn.isChecked():
            self.ladder.set_beat_marks(self._beat_steps())
        self._sync_insets()                        # set_rows lifted the accordion panel
        handles = self._stage_handles()
        self.canvas.set_guides(self._stage_guides(handles))
        self.canvas.set_edit(bool(handles))
        self.canvas.set_selected_step(self._selected_step)
        self.canvas.set_scene(self._stage_model(raw), handles=handles)

    def _sync_insets(self):
        """Seat THE accordion panel after any ladder refill: the settings card above row 0, or
        the open step editor under its row (add mode: AT the landing row, so the panel follows
        the typing point as Apply advances). At most one -- the modes are exclusive."""
        # "open" is the TARGET state (scene set by open_step, cleared by _close_editor) --
        # never visibility: the lift itself hides, and a never-shown test window lies anyway.
        if self.settings_btn.isChecked():
            self.ladder.set_inset(self.settings_card, at=0)
        elif self.editor.scene is not None:
            at = ((self.editor.step_i + 1) if self.editor.insert_at is None
                  else self.editor.insert_at)
            self.ladder.set_inset(self.editor, at=at)
        self._sync_stage()                         # the selection / the open panel just changed
        self._chain_tabs()

    def _chain_tabs(self):
        """Rebuilt rows join the window's focus chain LAST (after the toolbar, Deploy and the
        Inspector). Put them back in reading order: the scene bar, each row and its tools (the open
        step editor under its row), then the stage."""
        seq = [self.board_btn]
        lay = self.ladder._lay
        for n in range(lay.count()):
            w = lay.itemAt(n).widget()
            if isinstance(w, _StepRow):
                seq += [w] + [b for b in w.findChildren(QPushButton) if b.property("tool")]
            elif w is self.editor:
                seq += self.editor.tab_chain()
        seq += [self.stage_toggle, self.canvas]
        for a, b in zip(seq, seq[1:]):
            QWidget.setTabOrder(a, b)

    # -- edits (all through cutscenescan's pure ops; the shell checkpoints via on_edit) --
    def _after_edit(self, label):
        """One committed mutation of the open dict: re-render, then hand the shell its undo
        step. The doc renders FIRST so a standalone (shell-less) host still shows the edit."""
        if not cutscenescan.scene_rows(self._raw or {}):
            self._show_guide("noscene")            # the last scene was deleted
        else:
            if self._stack.currentWidget() is self._guide_page:
                self._stack.setCurrentWidget(self._content)   # a first scene on a bare field
            self._render()
        if self.on_edit and self._member:
            self.on_edit(self._member, label)
        if self._stage_busy:
            self._stage_moved = True               # a check in flight judged the OLD scenes: its rows
        #                                            must not paint (see _finish_stage)
        if self._stage_armed and self._wmesh is not None:
            self._restage_timer.start()            # the armed lane: re-judge on the warm mesh

    def _editor_dirty(self):
        """Would closing the step editor throw away the author's typing? Judged only from what
        the author can see. Add mode: a value in the visible value box. Edit mode: the editor's
        widgets differ from what they showed when the step was loaded (``_ed_typed``, re-taken
        at Apply and when a stage drag rewrites the value) -- so a step opens clean whatever
        keys it holds that the editor normalises, and an unreadable value typed in is typing."""
        ed = self.editor
        if ed.scene is None:
            return False
        if ed.insert_at is not None:
            return bool(ed.typed_state()["value"])
        return ed.typed_state() != self._ed_typed

    def _sync_unapplied(self):
        """The step editor's "not applied" mark, from the same judgement a refused gesture uses.
        Any change also ends a pending "Esc again to drop them"."""
        self._esc_asked = False
        self.editor.set_unapplied(self._editor_dirty())

    def _escape_editor(self):
        """Esc with the focus in the step editor. An armed stage pick is what it cancels first. A
        step with nothing to lose closes. One with changes says so and closes on a second Esc --
        a stray key must not throw typing away, and Close (a deliberate click) still drops at once."""
        ed = self.editor
        if ed.scene is None:
            return
        if ed.pick_btn.isChecked():
            self._disarm_stage_pick()
            return
        if self._editor_dirty() and not self._esc_asked:
            self._esc_asked = True
            ed.say("This step has changes that are not applied. Press Esc again to drop them, "
                   "or Apply to keep them.")
            widgets.set_state(ed.note, "warn")
            self._reveal_editor()
            return
        row = ed.step_i if ed.insert_at is None else None
        ed.close_btn.click()                       # the Close button's own path
        if row is not None and 0 <= row < len(self.ladder._rows):
            self.ladder._rows[row].setFocus(Qt.FocusReason.OtherFocusReason)   # back on the row it edited

    def _editor_refuses(self):
        """Refuse a gesture that would close (or reload) a DIRTY step editor, and say how to go
        on. A clean editor closes as before; nothing is ever applied on the author's behalf."""
        if not self._editor_dirty():
            return False
        self.editor.say("This step has changes that are not applied. Apply them, or "
                                 "Close to drop them, then try again.")
        widgets.set_state(self.editor.note, "error")
        self._reveal_editor()
        return True

    def _settings_dirty(self):
        """Would closing or rebuilding the scene-settings card throw the author's typing away? Its
        form's values differ from what it showed when built (``_settings_typed``, re-taken at Apply)."""
        if not self.settings_btn.isChecked() or self._settings_getters is None:
            return False
        return self._settings_values() != self._settings_typed

    def _settings_values(self):
        """What the card holds: its form's values and how the scene starts."""
        return (forms_qt.read(self._settings_getters), self._start_state())

    def _start_state(self) -> tuple:
        """The Starts controls as ``cutscenescan.start_state`` says a scene: ``(kind, npc, bubble)``."""
        kind = self.start_kind.currentData() or "load"
        npc = self.start_npc.currentText() if kind == "talk" else ""
        return (kind, npc, bool(self.start_bubble.isChecked()) if kind == "press" else False)

    def _set_start(self, state, npcs):
        """Show ``state`` in the Starts controls, the talk's list being the room's NPCs (and a name
        typed by hand that is not one of them, so the card never changes it unasked)."""
        kind, npc, bubble = state
        for w in (self.start_kind, self.start_npc, self.start_bubble):
            w.blockSignals(True)
        self.start_kind.setCurrentIndex(max(0, self.start_kind.findData(kind)))
        self.start_npc.clear()
        names = list(npcs) + ([npc] if npc and npc not in npcs else [])
        self.start_npc.addItems(names)
        self.start_npc.setCurrentIndex(names.index(npc) if npc in names else (0 if names else -1))
        self.start_bubble.setChecked(bool(bubble))
        for w in (self.start_kind, self.start_npc, self.start_bubble):
            w.blockSignals(False)
        self._on_start_changed(dirty=False)

    def _on_start_changed(self, *_a, dirty=True):
        """The Starts row shows what its choice needs (who, or the "!"), and says what it means."""
        kind = self.start_kind.currentData() or "load"
        self.start_npc.setVisible(kind == "talk")
        self.start_bubble.setVisible(kind == "press")
        self._start_need.setVisible(kind in ("talk", "press"))
        if getattr(self, "_raw", None) is None:
            words, state = "", ""
        else:
            words, state = cutscenescan.start_note(self._merged(), self._scene, kind,
                                                   self._start_state()[1])
        self.start_note.setText(words)
        widgets.set_state(self.start_note, state)
        self.start_note.setVisible(bool(words))
        if dirty and getattr(self, "_settings_getters", None) is not None:
            self._sync_settings_unapplied()

    def _settings_refuses(self):
        """The settings card's own refusal: a gesture that would rebuild or close a DIRTY card (another
        scene, Edit or + Step, a scene added, copied or removed) waits, and the card says how to go on.
        Clicking Settings again is the card's Close -- it drops the typing, as the step editor's does."""
        if not self._settings_dirty():
            return False
        self.settings_note.setText("These settings have changes that are not applied. Apply them, or "
                                   "Close the card to drop them, then try again.")
        widgets.set_state(self.settings_note, "error")
        self._reveal_panel(self.settings_card, self.settings_note)   # a long scene scrolled it away:
        return True                                # the refused gesture must not look dead

    def _refuses(self):
        """Refuse a gesture that would close or rebuild EITHER accordion panel while it holds typing."""
        return self._editor_refuses() or self._settings_refuses()

    def _new_flag(self, skip=None):
        """The once-flag to WRITE INTO a new scene (the shell's pick), or None to leave it to the build.
        A scene numbered by its place in the list changes number when an earlier scene is added or
        deleted, and a saved game then remembers the wrong scene as played; a stored number stays.
        ``skip``: the new scene's own ``("cutscene", index)`` when it is already in the list."""
        if not (self.flag_fn and self._member and self._raw is not None):
            return None
        return self.flag_fn(self._member, self._raw, "cutscene", skip)

    @_writes
    def _add_scene(self):
        if self._raw is None or self._refuses():
            return
        self._close_editor()                       # the selection moves to the new scene
        label = cutscenescan.add_scene(self._raw, flag=self._new_flag())
        self._scene = len(cutscenescan.scene_rows(self._raw)) - 1
        self._selected_step = None
        self._after_edit(label)
        # "Add scene..." promised more and asked nothing: the new scene opens its settings, at its name
        self._open_new_scene_settings(
            "A new scene. Give it a name, and say when it plays: with no beat or flag it can play "
            "any time the field loads.", focus="Scene name")

    @_writes
    def _dup_scene(self):
        if self._raw is None or self._refuses():
            return
        self._close_editor()                       # the selection moves to the copy
        label = cutscenescan.duplicate_scene(
            self._raw, self._scene, flag_fn=lambda j: self._new_flag(("cutscene", j)))
        k = self._scene
        self._scene += 1
        self._after_edit(label)
        # the copy plays when its original does, and two scenes that play at the same point are a
        # build error: every Duplicate made one. Its settings open, at the beat. A scene that waits
        # for the player is no clash -- the first one waiting takes the talk or the zone -- and says so.
        waits = cutscenescan.start_words(cutscenescan._block(self._raw, self._scene))
        self._open_new_scene_settings(
            (f"This copy waits for the same thing as scene #{k} ({waits}): while both can play, the "
             "one earlier in the list starts first. Give it a beat or a flag of its own."
             if waits else
             f"This copy plays at the same point of the story as scene #{k}, and two scenes cannot. "
             "Give it a beat or a flag of its own."), focus="Requires beat")

    def _open_new_scene_settings(self, words, *, focus):
        """Open the settings card on the scene just made, say ``words`` in it, and put the keyboard in
        the box labelled ``focus``."""
        self.settings_btn.setChecked(True)
        if not self.settings_btn.isChecked():      # (refused: the step editor held typing)
            return
        clash = any(self._scene in p["scenes"] and p["short"] == "plays with another scene"
                    for p in self._problems)
        self.settings_note.setText(words)
        widgets.set_state(self.settings_note, "warn" if clash else "")
        from PySide6.QtWidgets import QLineEdit
        box = next((le for le in self.settings_card.findChildren(QLineEdit)
                    if le.accessibleName() == focus), None)
        if box is not None:
            box.setFocus(Qt.FocusReason.OtherFocusReason)
            box.selectAll()
        self._reveal_panel(self.settings_card, self.settings_note)

    def _rail_menu(self, pos):
        """Right-click on a scene: what can be done to it. The press selects the scene first,
        through the list's own path (so an unapplied step or Settings still refuses)."""
        from PySide6.QtWidgets import QMenu
        it = self.rail.itemAt(pos)
        if it is None or self._raw is None:
            return
        self.rail.setCurrentRow(self.rail.row(it))
        if self._scene != self.rail.row(it):       # the switch was refused: nothing to act on
            return
        menu = QMenu(self.rail)
        for text, cb in self._rail_actions():
            menu.addAction(text).triggered.connect(lambda _=False, cb=cb: cb())
        menu.exec(self.rail.viewport().mapToGlobal(pos))

    def _rail_actions(self):
        """The scene menu's rows, as ``(text, callback)`` (a seam: a test reads them unshown)."""
        if self._readonly:
            return []
        return [("Name, and when it plays…", lambda: self.settings_btn.setChecked(True)),
                ("Duplicate scene", self._dup_scene),
                ("Delete scene", self._del_scene)]

    @_writes
    def _del_scene(self):
        if self._raw is None or self._refuses():
            return
        self._close_editor()
        k, n = self._scene, len(self._steps())
        label = cutscenescan.delete_scene(self._raw, self._scene)
        self._scene = max(0, self._scene - 1)
        self._selected_step = None
        self._after_edit(label)
        # no confirm (undo-first, as the step delete): say what went and how to get it back, where
        # the author is looking -- the next render puts the summary back
        said = f"Deleted scene #{k} ({n} step{'s' if n != 1 else ''}) — Ctrl+Z restores it."
        if self._stack.currentWidget() is self._guide_page:
            self._show_guide("noscene", said)      # that was the last scene
        else:
            self.head_sum.setText(said)

    # -- scene settings (Apply-committed: a per-keystroke checkpoint would spam undo) --
    def _toggle_settings(self, on):
        if on and self._editor_refuses():          # opening Settings closes the step editor: never a dirty one
            self.settings_btn.blockSignals(True)
            self.settings_btn.setChecked(False)
            self.settings_btn.blockSignals(False)
            return
        if on:
            self._close_editor()                   # the accordion holds ONE panel at a time
            self._fill_settings()                  # (NO show here -- the card may be parentless,
        else:                                      # and only set_inset shows, AFTER seating:
            self.settings_card.hide()              # the phantom-window flicker's other half)
        if self._raw is not None and self._stack.currentWidget() is self._content:
            self._render()                         # seat / clear the inset
            if on:
                self._balance_split(opened=True)   # the card opens inside a pane sized to rows

    def _settings_key(self, raw=None, scene=None):
        """What the settings form is built FROM: the scene and the values the form shows (not
        the steps -- a stage drag must not wipe a typed gate). Another field never reaches this
        comparison: show_field closes the card on a field switch (member AND path). ``raw`` /
        ``scene`` ask it of a buffer the shell is about to restore (default: the one shown)."""
        k = self._scene if scene is None else scene
        blocks = forms.all_blocks(((self._raw if raw is None else raw) or {}).get("cutscene"))
        if not 0 <= k < len(blocks):
            return None
        # the COUNT too: Apply writes by index, and a scene added or removed elsewhere can put a
        # twin with equal values (Duplicate Scene makes them) at this index (final review).
        # Scenes have no id of their own, so a change that KEEPS the count -- a hand-edited
        # .toml reloaded with one scene removed and another added -- is not seen here.
        # how it starts too -- but not where its zone's corners are: a drag on the stage must not
        # rebuild a card the author is typing in
        return (k, len(blocks), forms.entity_to_values(SETTINGS_SPEC, blocks[k]),
                cutscenescan.start_state(blocks[k]))

    def _fill_settings(self):
        self._settings_built = self._settings_key()
        self._settings_typed = None
        while self._settings_host.count():
            w = self._settings_host.takeAt(0).widget()
            if w is not None:
                w.hide()                           # hide-first teardown (the phantom-window law)
                w.setParent(None)
                w.deleteLater()
        blocks = forms.all_blocks((self._raw or {}).get("cutscene"))
        if not (0 <= self._scene < len(blocks)):
            self._settings_getters = None
            return
        form, getters = forms_qt.build_form(
            SETTINGS_SPEC,
            forms.entity_to_values(SETTINGS_SPEC, blocks[self._scene]),
            self.pal, pick=self.pick, wrap_width=None, on_change=self._sync_settings_unapplied)
        self._settings_host.addWidget(form)
        self._settings_getters = getters
        self._set_start(cutscenescan.start_state(blocks[self._scene]),
                        cutscenescan._npc_names(self._merged()))
        self._settings_typed = self._settings_values()   # what the card shows as built: the dirty test
        self.settings_note.setText("")
        widgets.set_state(self.settings_note, "")
        self._sync_settings_unapplied()

    @_writes
    def _apply_settings(self):
        if self._settings_getters is None or self._raw is None:
            return
        try:
            entity = forms.build_entity(SETTINGS_SPEC,
                                        forms_qt.read(self._settings_getters))
        except ValueError as e:
            self.settings_note.setText(str(e))
            widgets.set_state(self.settings_note, "error")
            return
        managed = tuple(f.key for f in SETTINGS_SPEC)
        start = self._start_state()
        if start[0] == "talk" and not start[1]:
            self.settings_note.setText("Pick who the player talks to, to start this scene.")
            widgets.set_state(self.settings_note, "error")
            return
        # What the card shows is applied from here on: re-snapshot BEFORE _after_edit, whose shell feed
        # asks has_unsaved() (a rebuild in it takes the new form's own snapshot). A value that keeps the
        # settings key (" 100" over 100) keeps this form, so without the re-snapshot it read as typing
        # for good, and its refusal note stayed up over a clean card: both go here.
        self._settings_typed = self._settings_values()
        self.settings_note.setText("")
        widgets.set_state(self.settings_note, "")
        self._sync_settings_unapplied()
        label = cutscenescan.apply_scene_settings(self._raw, self._scene, entity, managed)
        if start != cutscenescan.start_state(cutscenescan._block(self._raw, self._scene)):
            cutscenescan.set_scene_start(self._raw, self._scene, *start)
        self._after_edit(label)

    def _sync_settings_unapplied(self):
        """The card's mark, from its first change (and the Esc ask is over: a change after it is
        asked about again)."""
        self._settings_esc_asked = False
        if self._settings_getters is None or self._settings_typed is None:
            self.settings_unapplied.hide()
            return
        self.settings_unapplied.setVisible(self._settings_values() != self._settings_typed)

    def _escape_settings(self):
        """Esc in the settings card: it closes, and with changes it asks first (as the step editor)."""
        if not self.settings_btn.isChecked():
            return
        if self._settings_dirty() and not self._settings_esc_asked:
            self._settings_esc_asked = True
            self.settings_note.setText("These settings have changes that are not applied. Press Esc "
                                       "again to drop them, or Apply to keep them.")
            widgets.set_state(self.settings_note, "warn")
            self._reveal_panel(self.settings_card, self.settings_note)
            return
        self.settings_btn.setChecked(False)
        self.settings_btn.setFocus(Qt.FocusReason.OtherFocusReason)   # the keyboard: where it opened

    # -- the cast strip --
    def _render_cast(self, raw):
        """Rebuild the strip from the MERGED doc -- only when who is in the scene, or who could
        join it, changed (a rebuild takes the keyboard focus from the strip)."""
        rows = cutscenescan.cast_rows(raw, self._scene)
        cands = cutscenescan.cast_candidates(raw, self._scene)
        key = (tuple((r["name"], r["known"]) for r in rows), tuple(cands), self._readonly)
        if key == self._cast_key:
            return
        had_focus = self.cast_strip.isAncestorOf(self.focusWidget()) if self.focusWidget() else False
        self._cast_key = key
        while self._cast_flow.count():
            w = self._cast_flow.takeAt(0).widget()
            if w is not None:
                w.hide()                           # hide-first teardown (the phantom-window law)
                w.setParent(None)
                w.deleteLater()
        # a role label, not widgets.caption: that one word-wraps, and a wrapping label in a flow
        # row is given a sliver and cut (snap-caught: two clipped lines beside the box)
        if self._readonly:                         # a read-only field: who is in it, and no door
            cands = []
        lead = widgets.role_label("In this scene:" if rows else
                                  "Nobody is in this scene (narration only).", "caption")
        self._cast_flow.addWidget(lead)
        for r in rows:
            self._cast_flow.addWidget(self._cast_chip(r))
        self.cast_add = add = QComboBox()
        add.setAccessibleName("Add someone to this scene")
        add.addItem("Add someone…")                # row 0 is the box's own label, never a pick
        for name, label in cands:
            add.addItem(label, name)
        add.setEnabled(bool(cands))
        add.setToolTip(
            "Put the player or one of this room's characters into the scene, so its steps can "
            "move and animate them." if cands else
            "Everyone in this room is already in the scene. A new character is added in the "
            "Editor tab, then joins here.")
        add.activated.connect(self._on_cast_pick)
        self._cast_flow.addWidget(add)
        # The new children count NOW: a layout shows a widget it was given on the next pass of the
        # event loop, and until then (and until its first polish) the strip's height hint is its
        # bare margins -- the column re-laid twice and the stage jumped ten pixels on every scene
        # switch.
        # (Children of the strip: showing them opens no window.) The layout sits out the loop, so
        # the strip is laid once with everyone in it, not once per child shown.
        self._cast_flow.setEnabled(False)
        for n in range(self._cast_flow.count()):
            w = self._cast_flow.itemAt(n).widget()
            for c in [w, *w.findChildren(QWidget)]:
                c.ensurePolished()
            w.show()
        self._cast_flow.setEnabled(True)
        self._cast_flow.invalidate()
        if had_focus:
            add.setFocus()

    def _cast_chip(self, r):
        """One cast member: the name, and the tool that takes them out of the scene."""
        w = QWidget()
        w.setStyleSheet(widgets.TRANSPARENT)
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(1)
        # an unknown name says so in WORDS: a chip's ink is the chip rule's (a warn state does not
        # recolour it), and PROBLEMS carries the full sentence
        chip = widgets.role_label(
            r["label"] if r["known"] else f'{r["label"]} (not in this room)', "chip")
        if not r["known"]:
            chip.setToolTip(f'"{r["name"]}" is not a character in this room — add one with '
                            "that name in the Editor tab, or take this one out.")
        elif r["is_player"]:
            chip.setToolTip("The player's own character. Steps move it with the actor "
                            '"player".')
        h.addWidget(chip)
        out = QPushButton("✕")
        out.setProperty("role", "rowtool")
        out.setToolTip(f"Take {r['label']} out of this scene (Ctrl+Z undoes).")
        out.setAccessibleName(f"Take {r['label']} out of this scene")
        out.clicked.connect(lambda _=False, name=r["name"]: self._remove_cast(name))
        out.setVisible(not self._readonly)         # (an x that does nothing would only mislead)
        h.addWidget(out)
        return w

    def _on_cast_pick(self, idx):
        name = self.cast_add.itemData(idx) if self.cast_add is not None else None
        if self.cast_add is not None:
            self.cast_add.setCurrentIndex(0)       # the box is a door, not a value
        if name:
            self._add_cast(name)

    @_writes
    def _add_cast(self, name):
        if self._raw is None or self._refuses():
            return
        self._after_cast_edit(cutscenescan.add_cast(self._raw, self._scene, name))

    @_writes
    def _remove_cast(self, name):
        if self._raw is None or self._refuses():
            return
        self._after_cast_edit(cutscenescan.remove_cast(self._raw, self._scene, name))

    @_writes
    def _after_cast_edit(self, label):
        self._after_edit(label)
        if self.editor.scene is not None:          # an open (clean) step editor offers the new cast
            self.editor.set_cast(self._cast(), self._others())
            if self._ed_typed is not None:
                self._ed_typed = self.editor.typed_state()
            self._sync_unapplied()

    # -- step edits --
    def _step_targets(self, actor):
        """The places the open step can name. A blank actor is the sole cast member's (the build's
        own rule), so that one is left out of their own list too."""
        cast = self._cast()
        who = actor or (cast[0] if len(cast) == 1 else None)
        return cutscenescan.step_targets(self._merged(), who)

    def _others(self):
        """The room's people who are not in the shown scene: a step given to one adds them."""
        return [nm for nm, _lab in cutscenescan.cast_candidates(self._merged(), self._scene)]

    def _sync_turn_preview(self):
        """Show the turn the open editor holds on the stage as it is typed or picked: a tick out
        of its actor, where they stand by that step. None when the editor holds no turn."""
        if not hasattr(self, "canvas"):
            return
        ed, pv = self.editor, None
        if self._raw is not None and ed.scene is not None and ed.current_kind() == "turn":
            face = cutscenescan.face_byte(ed.value_line.text())
            cast = self._cast()
            who = ed.actor.currentText().strip() or (cast[0] if len(cast) == 1 else "")
            new = ed.insert_at is not None
            at = cutscenescan.position_before(cutscenescan.stage_model(self._raw, self._scene),
                                              who, ed.insert_at if new else ed.step_i)
            if face is not None and at:
                pv = {"x": at[0], "z": at[1], "face": face, "step": None if new else ed.step_i}
        self.canvas.set_facing_preview(pv)

    def _cast(self):
        blocks = forms.all_blocks((self._raw or {}).get("cutscene"))
        b = blocks[self._scene] if 0 <= self._scene < len(blocks) else {}
        return [str(a) for a in b["actors"]] if isinstance(b.get("actors"), list) else []

    def _block_now(self):
        blocks = forms.all_blocks((self._raw or {}).get("cutscene"))
        return blocks[self._scene] if 0 <= self._scene < len(blocks) else None

    def _steps(self):
        b = self._block_now() or {}
        return b.get("steps") if isinstance(b.get("steps"), list) else []

    @_writes
    def _edit_step(self, i):
        st = self._steps()
        if not 0 <= i < len(st):
            return
        if self._refuses():                        # this row's own pencil (or Enter on it) would fold
            return                                 # it, another's would load over it (or close Settings)
        if (self.editor.scene is not None and self.editor.insert_at is None
                and self.editor.step_i == i):
            self._close_editor()                   # reclicking the open row's Edit FOLDS it
            self._render()
            return
        if self.settings_btn.isChecked():
            self.settings_btn.setChecked(False)    # the accordion holds ONE panel at a time
        self._selected_step = i
        self.editor.open_step(self._scene, i, st[i], self._cast(), others=self._others())
        self._ed_block, self._ed_step = self._block_now(), st[i]
        self._ed_typed = self.editor.typed_state()
        self._sync_unapplied()                     # a step opens with nothing to apply
        self._render()                             # seats the editor under its row
        self._balance_split(opened=True)
        self._reveal_editor()

    @_writes
    def _add_step(self):
        if self._raw is None or self._refuses():
            return
        if self.settings_btn.isChecked():
            self.settings_btn.setChecked(False)
        at = (self._selected_step + 1) if self._selected_step is not None else len(self._steps())
        self.editor.open_step(self._scene, None, {"say": ""}, self._cast(), insert_at=at,
                              others=self._others())
        self._ed_block, self._ed_step = self._block_now(), None
        self._sync_insets()                        # no data changed -- just seat the panel
        self._balance_split(opened=True)
        self._reveal_editor()

    # -- the stage folds --
    def _stage_reasons(self) -> tuple:
        """What the stage has to show right now, as a comparable value: a stage pick waiting for
        its click, the storyboard, a stall painted on this scene, and the movement step being
        edited (the kind in the editor, so a new step counts the moment it becomes a walk) or,
        with no editor open, the movement step selected. A turn counts as movement: the stage
        draws the way its actor ends up facing. Empty = nothing: the stage may fold."""
        if self._raw is None:
            return ()
        out = []
        if self.editor.pick_btn.isChecked():
            out.append(("pick",))
        if self.board_btn.isChecked():
            out.append(("board",))
        if any(r.get("scene") == self._scene for r in self._verdicts):
            out.append(("stall", self._scene))
        if self.settings_btn.isChecked():          # Scene settings on a scene that waits in a zone:
            blocks = cutscenescan._blocks(self._raw)   # the zone is drawn there, to drag
            if (0 <= self._scene < len(blocks)
                    and cutscenescan.start_state(blocks[self._scene])[0] in ("walk", "press")):
                out.append(("zone", self._scene))
        if self.editor.scene is not None:
            if self.editor.current_kind() in STAGE_STEPS:
                at = (("new", self.editor.insert_at) if self.editor.insert_at is not None
                      else self.editor.step_i)
                out.append(("step", self._scene, at))
        elif self._selected_step is not None:
            st, i = self._steps(), self._selected_step
            if (0 <= i < len(st) and isinstance(st[i], dict)
                    and forms.step_key(st[i]) in STAGE_STEPS):
                out.append(("step", self._scene, i))
        return tuple(out)

    def _sync_stage(self, *, asked=False):
        """Open or fold the stage for what the doc shows now. ``asked``: the author just asked for
        something the stage shows (a pick, the storyboard, a check, a staging row), which ends a
        hand-close. Called after every change of selection, editor, verdicts or storyboard."""
        if not hasattr(self, "stage_pane"):
            return                                 # the editor's kind box fires while the page builds
        self._sync_turn_preview()                  # every path that changes what the editor holds ends here
        why = self._stage_reasons()
        if asked or (self._stage_dismissed is not None and why != self._stage_dismissed):
            self._stage_dismissed = None           # what it was closed over is no longer the case
        want = self._stage_pin or (bool(why) and self._stage_dismissed is None)
        squeezed = want and self._no_room_for_stage()
        self._set_stage_open(want and not squeezed)
        why_shut = ("" if self._stage_open else
                    "no room beside the open panel: close it, or make the window taller" if squeezed
                    else "opens for a step that moves or turns someone, a staging problem or the storyboard")
        if self.stage_why.fullText() != why_shut:  # only a CHANGE: this runs on every re-layout,
            self.stage_why.setText(why_shut)       # and a set text re-lays the pane it sits in
        # the header says ONE thing: why the stage is shut, or what its marks mean (child widgets
        # of a shown header: neither show() can make a window)
        if self.stage_why.isHidden() != self._stage_open:
            self.stage_why.setVisible(not self._stage_open)
            self.stage_key.setVisible(self._stage_open)
        self._sync_key()

    def key_items(self):
        """The marks the stage draws NOW, for its key -- read from the drawn stage itself: the
        storyboard's or the scene's, the drag's too-close ring while there is something to drag, and
        a stall first while the stage shows one."""
        drawn = self.canvas.drawn_tags
        items = BOARD_KEY if self.board_btn.isChecked() else STAGE_KEY + (KEY_TOO_CLOSE,)
        items = (KEY_STALL,) + tuple(items)
        return tuple(e for e in items if set(KEY_TAGS[e[2]]) & drawn)

    def _sync_key(self):
        self.stage_key.set_items(self.key_items(), STAGE_TURNED)

    def _no_room_for_stage(self) -> bool:
        """An open panel (the step editor, Scene settings) and the smallest stage do not both fit:
        the panel needs PANEL_FLOOR to show the row it edits, Apply and its note. Then the stage
        folds to its header and the panel has the pane -- for as long as the squeeze lasts. It is
        not the author's choice (the pin and a hand-close are untouched), so a taller window
        brings the stage back. A pane not laid out yet has room."""
        if not (self.settings_btn.isChecked() or self.editor.scene is not None):
            return False
        total = sum(self._vsplit.sizes())
        if total <= 0:
            return False
        if self.editor.pick_btn.isChecked():
            return False                           # a pick on the stage needs the stage: it opens
        smallest = self._fold_height() + self.canvas.minimumSizeHint().height()
        return total - smallest < self._panel_need()

    def _panel_need(self) -> int:
        """How much of the pane the open panel has to have, in px now. Scene settings: PANEL_FLOOR
        (its header and note). The step editor: down to its value and the value's hint -- up to
        the 300 px (at 100%) an opening panel is given anyway. The old floor was the header alone,
        so at 150% the editor of a walk showed its title and Apply, and nothing to fill in."""
        k = self._scale / 100
        floor = int(self.PANEL_FLOOR * k)
        if self.editor.scene is not None and not self.settings_btn.isChecked():
            return max(floor, min(self.editor.essential_height(), int(300 * k)))
        return floor

    def _on_stage_toggle(self, on):
        """The author's own press on the header: it stays where they put it."""
        self._stage_pin = bool(on)
        self._stage_dismissed = None if on else self._stage_reasons()
        self._sync_stage()

    def pin_stage(self, on=True):
        """Open the stage by hand (the header's press, for a host or a test)."""
        self._on_stage_toggle(on)

    def _fold_height(self):
        return self.stage_head.sizeHint().height()

    def _set_stage_open(self, on):
        self.stage_toggle.blockSignals(True)
        self.stage_toggle.setChecked(on)
        self.stage_toggle.blockSignals(False)
        self.stage_toggle.setText(("▾  " if on else "▸  ") + "Stage")
        if on == self._stage_open:
            return
        self._stage_open = on
        if not on:
            if self._split_chosen:                 # the author's own split comes back with the stage
                self._stage_kept = self._vsplit.sizes()[1]
            self.canvas.hide()
            self.stage_pane.setMaximumHeight(self._fold_height())   # the pane is its header: the
            return                                 # splitter hands the steps everything else
        self.stage_pane.setMaximumHeight(widgets._QWIDGETSIZE_MAX)
        self.canvas.show()                         # a child of the pane: no window of its own
        self.canvas.refit_on_show()
        self._balance_split(unfold=True)
        QTimer.singleShot(0, self._reveal_selected_row)

    def _reveal_selected_row(self):
        """The stage just took the lower part of the pane: the row it opened for stays in view."""
        i = self._selected_step
        if i is None or self.editor.scene is not None:
            return                                 # (an open editor reveals itself: _reveal_editor)
        rows = [w for w in (self.ladder._lay.itemAt(n).widget()
                            for n in range(self.ladder._lay.count())) if isinstance(w, _StepRow)]
        if 0 <= i < len(rows):
            self._lscroll.ensureWidgetVisible(rows[i], 0, 6)

    def _split_dragged(self, *_):
        self._split_chosen = True                  # the author's split is a choice: keep it
        self._dial_moved = False                   # ...over a dial change's re-applied guard too

    def eventFilter(self, obj, ev):                # noqa: N802 (Qt override)
        if (obj in (getattr(self, "stage_list", None), getattr(self, "problems_list", None))
                and obj is not None and ev.type() == QEvent.Type.FontChange):
            self._sync_stage_icons()               # the marks are the capitals' band of the list's font
            self._fit_problems()
        elif (obj is getattr(self, "problems_list", None) and ev.type() == QEvent.Type.Resize
                and ev.size().width() != ev.oldSize().width()):
            # the rows re-wrap to the new width, and the list is as tall as they are. Queued: the
            # list hears its resize before its viewport does, and the rows wrap to the VIEWPORT.
            QTimer.singleShot(0, self._fit_problems)
        elif (obj is getattr(self, "_vsplit", None) and ev.type() == QEvent.Type.Resize
                and (not self._split_chosen or self._dial_moved)):
            self._balance_timer.start()
        elif obj is getattr(self, "_hsplit", None) and ev.type() == QEvent.Type.Resize:
            self._rail_timer.start()
        return super().eventFilter(obj, ev)

    RAIL_SHARE = 0.4                               # the most of the pane the scene list asks for

    def rail_need(self) -> tuple:
        """``(floor, want)`` px for the scene list's column: the floor holds its buttons whole
        (Duplicate and Delete side by side, and Add scene), the want holds its rows too."""
        acts = self.dup_scene_btn.parentWidget().layout()
        floor = max(self.add_scene_btn.sizeHint().width(),
                    self.dup_scene_btn.sizeHint().width() + self.del_scene_btn.sizeHint().width()
                    + acts.spacing())
        r = self.rail
        rows = r.sizeHintForColumn(0) + 2 * r.frameWidth() + 8
        if r.verticalScrollBar().isVisible():
            rows += r.verticalScrollBar().sizeHint().width()
        return floor, max(floor, rows)

    def _fit_rail(self):
        """The scene list takes what its rows and its buttons need, up to RAIL_SHARE of the pane --
        never less than its buttons (they were cut to "Du..." and "Del..."), never what the author's
        own drag of the handle set."""
        floor, want = self.rail_need()
        if self._rail_col.minimumWidth() != floor:
            self._rail_col.setMinimumWidth(floor)
        total = sum(self._hsplit.sizes())
        if self._rail_chosen or total <= 0:
            return
        want = max(floor, min(want, int(total * self.RAIL_SHARE)))
        if self._hsplit.sizes()[0] != want:
            self._hsplit.setSizes([want, total - want])

    def _rail_dragged(self, *_):
        self._rail_chosen = True                   # the author's width, from here on

    def _balance_split(self, *, board=False, opened=False, dial=False, unfold=False):
        """THE one owner of the ladder / stage split. Until the author drags the handle, the
        ladder pane takes its content's height, up to half -- a short scene leaves no dead pane
        and the stage gets the rest. While a panel is open the split is left alone, except that
        opening a panel (the step editor or Scene settings) still gets a usable ladder (the old guard: up to 300 px at 100%,
        the stage keeps 140, both at 100%) -- and so does a DIAL change (``dial``, from
        :meth:`set_scale` and each re-layout after it): the guard is in dial units, so it is
        re-derived at the new rung, or, under a split the author dragged, the stage alone keeps
        its share at the new rung. The storyboard's
        toggle keeps the stage at least 200 px at 100% (or half), even under a dragged split.
        A FOLDED stage has no split to balance: its pane is pinned to its header (re-pinned here,
        so the pin follows the text dial) and the steps have the rest. ``unfold``: the stage just
        opened, so the pane's current sizes are the fold's and say nothing -- the stage gets its
        share anew (under a panel: what the panel's guard leaves it; under a split the author
        dragged: the height it had)."""
        self._board_rows()                         # which rows the storyboard shows: asked on every
        #                                            balance (a panel opened, the stage folded, the
        #                                            pane resized -- each can change the answer)
        if not self._stage_open:
            self.stage_pane.setMaximumHeight(self._fold_height())
            return
        s = self._vsplit.sizes()
        total = sum(s)
        if len(s) != 2 or total <= 0:
            return                                 # not laid out yet: the resize will come back
        k = self._scale / 100
        if unfold and self._split_chosen and self._stage_kept:
            stage = max(self._fold_height(), min(self._stage_kept, total - self._fold_height()))
            self._vsplit.setSizes([total - stage, stage])
            return
        if self.settings_btn.isChecked() or self.editor.scene is not None:
            if not (opened or dial or unfold):
                return                             # a panel's split is set when it opens, only
            need = int(300 * k)                    # the panel's guard, as it always was
            # ...and the stage's share is in dial units too: a flat 140 px was the one floor in
            # this method that did not hear the dial (audit :186)
            keep = int(self.STAGE_KEEP * k)
            # ...but never at the panel's cost in a short pane: the cast row above and the stage's
            # own header took height the steps used to have, and at 300 px the pane was left 79 --
            # Apply off screen. There the stage yields toward its header and the panel keeps its floor.
            keep = min(keep, max(self._fold_height(), total - self._panel_need()))
            if unfold:
                ladder = total - max(keep, total - need)
            elif opened or not self._split_chosen:
                ladder = s[0] if s[0] >= need else total - max(keep, total - need)
            else:                                  # a dial change under the author's own split
                ladder = max(0, min(s[0], total - keep))
        else:
            self._dial_moved = False               # no panel: the dial's floors below are re-read
            #                                        on every balance anyway
            floor = min(int(200 * k), total // 2)
            if self._split_chosen:
                ladder = s[0]
                if not board:
                    floor = 0                      # a dragged stage keeps its size
            else:
                content = (self._board_ladder_height() if self._board_short() else
                           self.ladder.sizeHint().height() + 2 * self._lscroll.frameWidth())
                ladder = min(content, total // 2)
            ladder = max(0, min(ladder, total - floor))
        if ladder != s[0]:
            self._vsplit.setSizes([ladder, total - ladder])

    def _reveal_editor(self):
        """Bring the editor into view TOP FIRST, with the row above it (the line being edited, or
        the one an add lands after): Apply/Close and the conversation. A panel taller than the
        viewport is never centred -- that scrolled its header and its row away. Otherwise the
        least scroll that shows the whole panel. Deferred: the rows were just rebuilt, and their
        geometry exists only once the layout has run."""
        QTimer.singleShot(0, self._scroll_to_editor)

    def _reveal_panel(self, panel, note):
        """:meth:`_reveal_editor` for either accordion panel (the settings card's refusal too): its
        top, the row above it, and its note -- deferred, the same rules."""
        QTimer.singleShot(0, lambda: self._scroll_to_panel(panel, note))

    def _scroll_to_editor(self):
        if self.editor.scene is not None:
            self._scroll_to_panel(self.editor, self.editor.note)

    def _scroll_to_panel(self, panel, note):
        lay = self.ladder._lay
        idx = lay.indexOf(panel)
        if idx < 0:
            return                                 # closed (or moved off) before the layout ran
        from PySide6.QtCore import QCoreApplication, QEvent
        for _ in range(4):                         # a first seat's rows, and a note that just grew: each
            QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)   # nested layout posts
        #                                            its parent's request only as it runs (one per level)
        above = lay.itemAt(idx - 1).widget() if idx > 0 else None
        top = (above if above is not None else panel).y() - 8
        bottom = panel.geometry().bottom() + 8
        sb = self._lscroll.verticalScrollBar()
        vh = self._lscroll.viewport().height()
        need = self.editor.essential_height() if panel is self.editor else 0
        if need and need + 4 <= vh < (panel.y() - top) + need:
            top = panel.y() - 4                    # room for the fields to fill in OR for the row
            #                                        above them, not both: the fields win (the
            #                                        editor's title names the step). Where even
            #                                        the fields do not fit, the row stays.
        lo, hi = bottom - vh, max(0, top)
        sb.setValue(hi if lo > hi else max(lo, min(sb.value(), hi)))
        if note.isVisible():                       # in a pane too short for the row above, the
            self._lscroll.ensureWidgetVisible(note, 0, 4)   # header AND the words: the words win
                                                   # (Apply sits right above them)

    def _close_editor(self):
        self.editor.hide()                         # hidden takes no space; the next refill lifts it
        self.editor.scene = self.editor.step_i = self.editor.insert_at = None
        self._ed_block = self._ed_step = None
        self._disarm_stage_pick()
        self._sync_stage()                         # the step it opened for is no longer being edited

    def _editor_locate(self, raw):
        """``(scene, step)`` indices of the open editor's scene dict and step dict in ``raw``,
        found by IDENTITY (ADD mode: ``(scene, None)``), or None when either is gone. An index
        is only where a row sits NOW -- an in-place writer shifts it under the editor."""
        blocks = forms.all_blocks((raw or {}).get("cutscene"))
        k = next((n for n, b in enumerate(blocks) if b is self._ed_block), None)
        if k is None or self.editor.insert_at is not None:
            return None if k is None else (k, None)
        st = blocks[k].get("steps") if isinstance(blocks[k].get("steps"), list) else []
        i = next((n for n, s in enumerate(st) if s is self._ed_step), None)
        return None if i is None else (k, i)

    def _rebind_editor(self, raw):
        """A NEW buffer (undo / redo / reload) holds copies, so identity is lost and the editor's
        scene must be re-found by its contents. ITS OWN INDEX FIRST, and under both rules: the
        scene there is still equal to the one it opened on, or (edit mode) its row still holds an
        equal step. Only when its own index fails both may it move, and then only to the ONE
        other scene equal to it -- with duplicated scenes about ("Duplicate scene" makes them
        routine), "some equal scene" used to carry the editor into a scene the author never
        opened, and Apply wrote their line there. Otherwise unbind: the caller closes."""
        k = self._rebind_find(raw)
        if k is None:
            self._ed_block = self._ed_step = None
            return
        old = self._ed_block.get("steps") if isinstance(self._ed_block, dict) else None
        self._ed_block = forms.all_blocks((raw or {}).get("cutscene"))[k]
        if self.editor.insert_at is None:
            self._ed_step = self._ed_block["steps"][self.editor.step_i]
            return
        st = self._ed_block.get("steps")
        at = _landing_row(old if isinstance(old, list) else [], st if isinstance(st, list) else [],
                          self.editor.insert_at)
        if at != self.editor.insert_at:            # rows came or went around the landing row (an
            self.editor.insert_at = at             # undone line above it): it moves WITH its rows,
            self.editor._sync_with_prev()          # so the next line still lands between the same two
            self.editor.title.setText(f"New step — lands at row {at}")

    def _rebind_find(self, raw):
        """The scene index :meth:`_rebind_editor` binds to in the new buffer ``raw``, or None (it
        unbinds). Pure, so the shell can ask BEFORE an undo whether the editor would survive it.

        ADD mode needs only a scene to insert into, so when nothing equal is found it falls back to
        its own index while the dispatch keeps its scene count: an undone line changed the scene's
        content, not which scene sits there (GUI audit -- an Apply then Ctrl+Z closed the editor
        with the next line half-typed). A changed count means scenes moved: no fallback."""
        blocks = forms.all_blocks((raw or {}).get("cutscene"))
        k0, i = self.editor.scene, self.editor.step_i
        add = self.editor.insert_at is not None

        def own(n):
            if not 0 <= n < len(blocks):
                return False
            if blocks[n] == self._ed_block:
                return True
            st = blocks[n].get("steps") if isinstance(blocks[n].get("steps"), list) else []
            return (not add) and 0 <= i < len(st) and st[i] == self._ed_step

        k = k0 if own(k0) else None
        if k is None:
            equal = [n for n in range(len(blocks)) if n != k0 and blocks[n] == self._ed_block]
            k = equal[0] if len(equal) == 1 else None
        if (k is None and add and k0 is not None and 0 <= k0 < len(blocks)
                and len(blocks) == len(forms.all_blocks((self._raw or {}).get("cutscene")))):
            k = k0
        return k

    @_writes
    def _apply_step(self):
        if self._raw is None:
            return
        try:
            step = self.editor.read_step()
        except ValueError as e:
            self.editor.say(str(e))
            widgets.set_state(self.editor.note, "error")
            self._reveal_editor()
            return
        loc = self._editor_locate(self._raw)
        if loc is None:                            # its scene or its step is gone (an edit elsewhere)
            self.editor.say("This step is no longer in the scene (it was removed "
                                     "elsewhere) — Close, then open the step again.")
            widgets.set_state(self.editor.note, "error")
            self._reveal_editor()
            return
        k = self.editor.scene = loc[0]
        if loc[1] is not None:
            self.editor.step_i = loc[1]
        self.editor.say("")
        widgets.set_state(self.editor.note, "")
        self._disarm_stage_pick()                  # Apply ends the pick (it would steal a drag)
        # the step is given to somebody of the room who is not in this scene: they join it, in the
        # same edit (one Ctrl+Z takes back both)
        joins = step.get("actor") if step.get("actor") in set(
            nm for nm, _lab in cutscenescan.cast_candidates(self._merged(), k)) else None
        if joins:
            cutscenescan.add_cast(self._raw, k, joins)
        joined = f" ({cutscenescan.cast_label(joins)} joins the scene)" if joins else ""
        if self.editor.insert_at is not None:      # ADD: insert, then ADVANCE -- the next Apply
            at = min(self.editor.insert_at,        # lands the NEXT line. The conversation loop
                     len(self._ed_block.get("steps") or []))   # (clamped: rows may have gone)
            label = cutscenescan.add_step(self._raw, k, at, step)   # the old form's
            self.editor.insert_at = at + 1         # same-kind overwrite made impossible.
            self.editor._sync_with_prev()          # a new row: with_prev is judged by row too
            self.editor.title.setText(f"New step — lands at row {self.editor.insert_at}")
            self._selected_step = at
            self.editor.value_text.clear()         # both: a value carried across a kind
            self.editor.value_line.clear()         # switch must not linger in the hidden box
            self._after_edit(label + joined)
            if joins:
                self.editor.set_cast(self._cast(), self._others())
            self._reveal_editor()                  # the panel just advanced a row -- keep it in view
        else:
            i = self.editor.step_i
            label = cutscenescan.update_step(self._raw, k, i, step,
                                             managed=STEP_EDITOR_KEYS)
            self._ed_step = self._ed_block["steps"][i]     # update_step wrote a NEW dict there
            self._ed_typed = self.editor.typed_state()     # what is shown is now applied
            self._sync_unapplied()
            self._selected_step = i
            self._after_edit(label + joined)
            if joins:
                self.editor.set_cast(self._cast(), self._others())

    @_writes
    def _move_step(self, i, delta):
        st = self._steps()
        j = i + (1 if delta > 0 else -1)
        if not (0 <= i < len(st)) or not (0 <= j < len(st)):
            return                                 # the boundary: nothing to move past
        if self._editor_refuses():
            return
        self._close_editor()                       # indices shift under a structural edit
        label = cutscenescan.move_step(self._raw, self._scene, i, delta)
        if self._selected_step == i:
            self._selected_step = j
        elif self._selected_step == j:             # the neighbour swapped INTO i: the selection
            self._selected_step = i                # follows its step, not the row number
        self.ladder._follow = j                    # the keyboard stays on the moved step
        self._after_edit(label)

    @_writes
    def _move_step_to(self, i, j):
        """A step dragged to index ``j``: ONE edit (and one undo), however far it went."""
        st = self._steps()
        if not (0 <= i < len(st)) or not (0 <= j < len(st)) or i == j:
            return
        if self._editor_refuses():
            return
        self._close_editor()                       # indices shift under a structural edit
        label = cutscenescan.move_step_to(self._raw, self._scene, i, j)
        s = self._selected_step
        if s == i:
            self._selected_step = j                # the selection follows its step
        elif s is not None and i < s <= j:
            self._selected_step = s - 1
        elif s is not None and j <= s < i:
            self._selected_step = s + 1
        self.ladder._follow = j
        self._after_edit(label)

    @_writes
    def _dup_step(self, i):
        if not 0 <= i < len(self._steps()) or self._editor_refuses():
            return
        self._close_editor()
        label = cutscenescan.duplicate_step(self._raw, self._scene, i)
        self._selected_step = i + 1
        self.ladder._follow = i + 1                # ...on the copy
        self._after_edit(label)

    @_writes
    def _del_step(self, i):
        if not 0 <= i < len(self._steps()) or self._editor_refuses():
            return
        self._close_editor()
        label = cutscenescan.remove_step(self._raw, self._scene, i)
        sel = self._selected_step
        if sel is not None and sel > i:            # a step AFTER the removed row moved up one:
            self._selected_step = sel - 1          # keep it selected, not whatever slid under its index
        if self._selected_step is not None and self._selected_step >= len(self._steps()):
            self._selected_step = None
        self._after_edit(label)

    # -- the stage as an INPUT device --
    def _pick_anim_for_step(self, actor, current):
        if self.pick_anim and self._member:
            return self.pick_anim(self._member, actor, self._cast(), current)
        return None

    def _arm_stage_pick(self, on=True):
        """The pick button's toggle. Armed SHOWS: the button stays pressed and the stage wears a
        crosshair, because the next left press on the stage is taken (not a drag, not a pan)."""
        if not on:
            self._disarm_stage_pick()
            return
        self.canvas.on_sim_click = self._stage_picked
        self.canvas.set_sim_mode(True)             # the base canvas's one-click input lane
        self.canvas.viewport().setCursor(Qt.CursorShape.CrossCursor)
        self._sync_stage(asked=True)               # a pick needs the stage, even one closed by hand

    def _disarm_stage_pick(self):
        self.editor.pick_btn.setChecked(False)
        if self.canvas.on_sim_click is not None:
            self.canvas.on_sim_click = None
            self.canvas.set_sim_mode(False)
            self.canvas.viewport().setCursor(Qt.CursorShape.OpenHandCursor)   # the pan's own
        self._sync_stage()                         # no pick is waiting on the stage any more

    def _stage_picked(self, x, z):
        self._disarm_stage_pick()
        self.editor.value_line.setText(f"{int(round(x))}, {int(round(z))}")

    def _stage_handles(self):
        """What the stage lets the author drag: the selected movement step's target (:meth:`_step_handles`),
        or, with none, the corners of the zone a waiting scene starts in."""
        return self._step_handles() or self._zone_handles()

    def _zone_handles(self):
        """The corners of this scene's zone (``trigger = { zone = [...] }``) as drag handles."""
        if self._raw is None or self._readonly:
            return None
        zone = (cutscenescan.stage_model(self._merged(), self._scene).get("trigger") or {}).get("zone")
        if not zone:
            return None
        k = self._scene
        return [{"id": ("zone_pt", k, j), "x": p[0], "z": p[1], "kind": "target",
                 "label": f"zone corner {j + 1}", "list_id": None} for j, p in enumerate(zone)]

    def _step_handles(self):
        """The SELECTED movement step's target as a draggable handle (a path: one per point) —
        the ``stage_handles`` row schema, so the inherited drag machinery works unchanged.
        Dragging a NAMED target rewrites it to the literal coordinate; the op's label says so."""
        i = self._selected_step
        self._stage_actor = None
        if i is None or self._raw is None or self._readonly:   # (a read-only stage drags nothing)
            return None
        model = cutscenescan.stage_model(self._merged(), self._scene)
        leg = next((leg for leg in model["legs"] if leg["step"] == i), None)
        if leg is None:
            return None
        self._stage_actor = leg["actor"]           # whose walk it is: the guide's walker
        k = self._scene
        if leg["kind"] == "path":
            return [{"id": ("path_pt", k, i, j), "x": p[0], "z": p[1], "kind": "target",
                     "label": f"step {i} path point {j}", "list_id": ("path_pt", k, i, j)}
                    for j, p in enumerate(leg["points"][1:])]
        return [{"id": ("target", k, i), "x": leg["points"][-1][0], "z": leg["points"][-1][1],
                 "kind": "target", "label": f"step {i} {leg['kind']} target", "list_id": None}]

    def _stage_guides(self, handles):
        """The jam guide on the selected step's walk target(s): the walker's own reach, and the live objects
        its walk must keep clear of at this scene's beat -- the build's OWN list (``build._walk_obstacles``),
        so a ring the drag turns red is the stall Check reports there."""
        actor = getattr(self, "_stage_actor", None)
        if not handles or actor is None or self._raw is None:
            return {}
        from .. import build as _build
        raw = self._merged()
        blocks = cutscenescan._blocks(raw)
        if not 0 <= self._scene < len(blocks):
            return {}
        project = _build.FieldProject(raw, ".")
        walker = _build._object_reach(project, actor)
        others = [(label, p[0], p[1], r) for label, p, r in
                  _build._walk_obstacles(project, actor, _build._scene_beat(blocks[self._scene]))]
        return {h["id"]: (walker, others) for h in handles}

    def _say_problem(self, text):
        self.problems_lbl.setText(text)
        widgets.set_state(self.problems_lbl, "warn")

    @_writes
    def _on_stage_move(self, hid, x, z):
        if self._raw is None:
            return
        if hid[0] == "zone_pt":                    # a corner of the zone a waiting scene starts in
            _kind, k, j = hid
            self._after_edit(cutscenescan.set_zone_point(self._raw, k, j, x, z))
            return
        if hid[0] == "target":
            _kind, k, i = hid
            label = cutscenescan.set_step_target(self._raw, k, i, x, z)
        else:
            _kind, k, i, j = hid
            label = cutscenescan.set_step_target(self._raw, k, i, x, z, waypoint=j)
        self._show_dragged_value(k, i)
        self._after_edit(label)

    def _show_dragged_value(self, k, i):
        """A stage edit of the OPEN step lands in the editor's value too -- else its next
        Apply writes the old target back over the drag."""
        if (self.editor.scene is not None and self._editor_locate(self._raw) == (k, i)
                and self.editor.current_kind() == forms.step_key(self._ed_step)):
            self.editor.value_line.setText(forms.step_value_text(self._ed_step))
            if self._ed_typed is not None:         # the drag is applied: not the author's typing
                self._ed_typed["value"] = self.editor.value_line.text()

    @_writes
    def _on_stage_insert(self, lid):
        _kind, k, i, j = lid
        try:
            label = cutscenescan.insert_path_point(self._raw, k, i, j)
        except ValueError as e:                    # a NAMED point: refuse and say why
            self._say_problem(str(e))
            return
        self._show_dragged_value(k, i)
        self._after_edit(label)

    @_writes
    def _on_stage_delete(self, lid):
        _kind, k, i, j = lid
        try:
            label = cutscenescan.delete_path_point(self._raw, k, i, j)
        except ValueError as e:                    # the 1-point floor: refuse and say why
            self._say_problem(str(e))
            return
        self._show_dragged_value(k, i)
        self._after_edit(label)

    # -- the storyboard strip --
    def _toggle_board(self, on):
        self.board_bar.setVisible(on)
        self._sync_stage(asked=on)                 # the storyboard plays ON the stage
        if on:
            # The board first: it decides which rows a short pane shows, and how tall the strip is
            # (its ledger line shows only for an error). The strip takes its height from this
            # split, so lay it out, then set the split (the stage re-fits itself). The strip
            # settles to its final height a turn of the event loop later; the balance timer
            # sets the split again then.
            self._refresh_board()
            self._vsplit.parentWidget().layout().activate()
            self._balance_split(board=True)
        else:
            self.board_play.setChecked(False)      # the strip is gone: nothing plays
            self._board = None
            self.ladder.set_beat_marks(())
            self.canvas.set_storyboard(None)   # (the rows it folded away come back with the
            #                                    balance _sync_stage ran above: _board_rows)

    def _beat_pos(self):
        return self.board_slider.value()

    PLAY_MS = (1200, 60, 4500)                     # a moment's time: base, per letter of its line, most

    def moment_ms(self, k) -> int:
        """How long Play holds moment ``k``: long enough to read its line."""
        beats = (self._board or {}).get("beats") or []
        if not 0 <= k < len(beats):
            return self.PLAY_MS[0]
        base, per, most = self.PLAY_MS
        return min(most, base + per * len(str(beats[k].get("say") or "")))

    def _play_board(self, on):
        self.board_play.setText("Pause" if on else "Play")
        beats = (self._board or {}).get("beats") or []
        if not on or not beats or (self._board or {}).get("error"):
            self._play_timer.stop()
            if on:                                 # nothing to play: the button does not stay on
                self.board_play.setChecked(False)
            return
        if self._beat_pos() >= len(beats) - 1:     # at the end: from the start
            self._show_beat(0)
        self._play_timer.start(self.moment_ms(self._beat_pos()))

    def _play_next(self):
        beats = (self._board or {}).get("beats") or []
        if not (self.board_play.isChecked() and self.board_btn.isChecked() and beats):
            self.board_play.setChecked(False)
            return
        k = self._beat_pos() + 1
        if k >= len(beats):
            self.board_play.setChecked(False)      # the last moment stays on show
            return
        self._show_beat(k)
        if k >= len(beats) - 1:
            self.board_play.setChecked(False)
        else:
            self._play_timer.start(self.moment_ms(k))

    def _beat_steps(self):
        b = (self._board or {}).get("beats") or []
        k = max(0, min(self._beat_pos(), len(b) - 1))
        return set(b[k]["step_idxs"]) if b else set()

    def _refresh_board(self):
        """(Re)build the storyboard for the selected scene — pure dict work on the GUI
        thread (routing only when the staging mesh is already warm; the cold path draws
        straight legs and the ledger says so)."""
        self._board = cutscenescan.storyboard(self._merged(), self._base_dir(),
                                              self._wmesh, self._scene)
        beats = self._board.get("beats") or []
        err = self._board.get("error")
        self.board_slider.blockSignals(True)
        self.board_slider.setMaximum(max(0, len(beats) - 1))
        self.board_slider.setEnabled(bool(beats))
        self.board_slider.blockSignals(False)
        if err:
            self._board_text(err)
            widgets.set_state(self.board_say, "error")
            self.board_pos.setText("")
            self.board_note.setFullText("The storyboard needs every place and person in the scene "
                                        "to exist. Fix the marked step, or run Check in the toolbar.")
            self.board_note.setVisible(True)
            self.ladder.set_beat_marks(())
            self.canvas.set_storyboard(None)
            return
        widgets.set_state(self.board_say, "")
        notes = self._board.get("notes") or []
        # The strip's third line ("offline storyboard -- moments, not seconds (hover for why)") cost
        # the stage a line of height at every size to point at a tooltip. The count beside the
        # slider says "moment", and carries that tooltip; the line shows only for an error.
        self.board_note.setFullText("")
        self.board_note.setToolTip("\n".join(notes))
        self.board_note.setVisible(False)
        self._board_why = "\n".join(notes)
        if not beats:                              # every step deleted: nothing of the old board
            self._board_text("No steps yet — add one to storyboard this scene.", placeholder=True)
            self.board_pos.setText("")
            self.ladder.set_beat_marks(())
            self.canvas.set_storyboard(None)
            return
        self._show_beat(min(self._beat_pos(), max(0, len(beats) - 1)))

    def _on_board_scrub(self, v):
        if self._board is not None:
            self._show_beat(v)

    def _show_beat(self, k):
        beats = (self._board or {}).get("beats") or []
        if not beats:
            return
        k = max(0, min(int(k), len(beats) - 1))
        self.board_slider.blockSignals(True)
        self.board_slider.setValue(k)
        self.board_slider.blockSignals(False)
        b = beats[k]
        self.board_pos.setText(f"moment {k + 1} of {len(beats)}")
        if b["say"] is not None:
            ww = cutscenescan.wrap_width(self._merged())
            line = cutscenescan.say_as_built(b["say_speaker"], b["say"])   # the build's line
            self._board_text(_dlg.wrap_preview(line, ww) if ww is not None else line)
        else:                                      # what happens instead ("(no line at this moment)"
            rows = cutscenescan.ladder_rows(self._merged(), self._scene)   # said what was missing)
            self._board_text(cutscenescan.moment_words(rows, b["step_idxs"]), placeholder=True)
        self.ladder.set_beat_marks(set(b["step_idxs"]))
        self.canvas.set_storyboard(self._board, k)
        self._board_rows()

    BOARD_STAGE = 200                              # px AT 100%: the stage the storyboard plays on

    def _board_short(self) -> bool:
        """The pane cannot hold the whole step list AND a stage worth watching the storyboard on.
        Judged from the pane and the whole list only -- never from the moment on show -- so the
        split does not move while the author steps through the moments."""
        if not (self.board_btn.isChecked() and self._board and not self._board.get("error")
                and (self._board.get("beats") or []) and self._stage_open
                and self.editor.scene is None and not self.settings_btn.isChecked()):
            return False
        total = sum(self._vsplit.sizes())
        full = self.ladder.rows_height() + 2 * self._lscroll.frameWidth()
        return total > 0 and full + int(self.BOARD_STAGE * self._scale / 100) > total

    def _board_rows(self):
        """While the storyboard plays in a short pane, the step list shows the steps of the moment
        on show and the stage has the rest (at 150% in a small window the stage was 81 px tall
        under three rows: measured). The count beside the slider says so."""
        beats = (self._board or {}).get("beats") or []
        short = self._board_short()
        self.ladder.set_only(self._beat_steps() if short else None)
        if beats and self.board_btn.isChecked() and not (self._board or {}).get("error"):
            k = max(0, min(self._beat_pos(), len(beats) - 1))
            self.board_pos.setText(f"moment {k + 1} of {len(beats)}"
                                   + (" · its steps only" if short else ""))
            self.board_pos.setToolTip(
                ("The pane is too short for every step and the stage, so the list shows this "
                 "moment's steps. Turn the storyboard off to see them all.\n\n" if short else "")
                + getattr(self, "_board_why", ""))

    def _board_ladder_height(self) -> int:
        """The ladder's height while only a moment's rows show: the TALLEST moment's, so stepping
        through the moments does not resize the stage under the author's eyes."""
        beats = (self._board or {}).get("beats") or []
        return max((self.ladder.rows_height(set(b["step_idxs"])) for b in beats), default=0) \
            + 2 * self._lscroll.frameWidth()

    def _board_text(self, text, *, placeholder=False):
        """The strip's line: the game window's mono for a real line (or the error), a quiet
        caption for a placeholder -- an empty state must not out-shout the scene title."""
        self.board_say.setProperty("role", "caption" if placeholder else None)
        self.board_say.setProperty("mono", not placeholder)
        widgets.repolish(self.board_say)
        self.board_say.setText(text)

    # -- the staging lane (the one disk read; the shell's old strip, moved home) --
    def stage_now(self, *, sync=False, warm=False):
        """Check the staging. An explicit check (the button) reads the walkmesh from the SAVED
        file every time, as its tooltip promises -- a regenerate or re-export may have replaced
        it. Only the automatic re-judge (``warm=True``) rides the cached mesh."""
        raw = self._merged()
        if self._stage_busy or self._raw is None:
            return
        self._stage_explicit = not warm            # only the author's own check moves the view
        if not cutscenescan.has_cast_scene(raw):
            res = cutscenescan.StagingResult(
                scenes=len(cutscenescan.scene_rows(raw)))
            self._finish_stage((self._stage_gen, res, [], self._wmesh))
            return
        wmesh = self._wmesh if warm else None
        if wmesh is None and not self._path:
            self.stage_note.setText("This document has no saved file yet — the walkmesh "
                                    "comes from disk, so save first, then check.")
            widgets.set_state(self.stage_note, "warn")
            return
        self._stage_busy = True
        self._stage_moved = False
        self.stage_btn.setEnabled(False)
        self._stage_label("Checking…")
        import copy as _copy
        snap = _copy.deepcopy(raw)                 # the worker must never race the GUI's dict
        gen, path = self._stage_gen, self._path
        flags = self.flag_names_fn() if self.flag_names_fn else None
        base = self._base_dir()
        if sync:                                   # the deterministic test/snap lane
            self._finish_stage((gen, *self._stage_work(path, snap, base, wmesh, flags)))
            return
        threading.Thread(target=self._stage_worker,
                         args=(gen, path, snap, base, wmesh, flags), daemon=True).start()

    @staticmethod
    def _stage_work(path, raw, base_dir, wmesh, flag_names):
        # NEVER raises: an exception out of the worker used to strand the old form's button
        # disabled and reading "Checking…" forever -- _finish_stage is the only re-enable.
        try:
            if wmesh is None:
                wmesh, err = cutscenescan.load_walkmesh(path, flag_names)
                if wmesh is None:
                    res = cutscenescan.StagingResult()
                    res.error = f"No walkmesh resolved — {err}"
                    return res, [], None
            res = cutscenescan.check_staging(raw, base_dir, wmesh)
            rows = cutscenescan.stage_verdicts(raw, base_dir, wmesh)
            return res, rows, wmesh
        except Exception as e:                     # noqa: BLE001 -- the message is the teaching
            res = cutscenescan.StagingResult()
            res.error = f"Could not check the staging — {e}"
            return res, [], wmesh                  # None only when no floor was loaded

    def _stage_worker(self, gen, path, raw, base_dir, wmesh, flags):
        payload = (gen, *self._stage_work(path, raw, base_dir, wmesh, flags))
        try:
            self._stage_done.emit(payload)         # RuntimeError-guarded: the doc may be dead
        except RuntimeError:
            pass

    def _finish_stage(self, payload):
        gen, res, rows, wmesh = payload
        if gen != self._stage_gen:
            return                                 # a stale field's verdicts never paint
        self._last_stage = res                     # the tests'/snaps' deterministic readback
        self._stage_busy = False
        self.stage_btn.setEnabled(True)
        self._stage_label("Check staging")
        if wmesh is not None:
            self._wmesh = wmesh
            self._stage_armed = True
            self._floor_for = (self._member, self._path)   # the check just read the saved floor:
            self.canvas.set_floor(cutscenescan.floor_edges(wmesh))   # the stage shows that one
        else:                                      # the floor did not load: nothing may be judged
            self._wmesh = None                     # on the OLD one (an edit's re-judge would paint
            self._stage_armed = False              # its checkmark over this error)
            self._restage_timer.stop()
        self.stage_note.setText(res.summary())
        widgets.set_state(self.stage_note,
                          "warn" if (res.warnings or res.skipped or res.error) else "")
        self._verdicts = list(rows or [])
        if getattr(self, "_stage_moved", False):   # the scenes were edited while this ran: a stall
            self._stage_moved = False              # would paint on whichever scene now has its
            self._verdicts = []                    # number. Paint nothing; judge the doc as it is.
            if self._stage_armed and self._wmesh is not None:
                self._restage_timer.start()
        self.stage_list.clear()
        unused = list(self._verdicts)              # each sentence is ONE verdict row's own text
        for w in res.warnings:                     # (stage_verdicts is parity-fenced to it)
            v = next((r for r in unused if r["text"] == w), None)
            if v is not None:
                unused.remove(v)
            self._stage_item(self._scene_words(w), v, "warn")
        for lbl, why in res.skipped:
            k = int(lbl.split("#")[1]) if "#" in lbl else 0
            self._stage_item(f"{self._scene_words(lbl)} not checked — {why}", {"scene": k}, "skipped")
        self.stage_list.setVisible(self.stage_list.count() > 0)
        self._paint_verdicts()
        was_open = self._stage_open
        self._sync_stage(asked=self._stage_explicit)   # a stall on this scene opens the stage
        if self._stage_explicit:                   # the author asked: show them where it stalls
            mine = [r for r in self._verdicts if r.get("scene") == self._scene]
            if mine and was_open:
                self.canvas.reveal_verdict(mine[0])
            elif mine:                             # it opened for this: the fit shows the stall
                self.canvas._fit_pending = True
        if self.board_btn.isChecked():
            self._refresh_board()                  # the warm mesh upgrades straight legs to routes

    @staticmethod
    def _scene_words(text):
        """The build labels a scene ``[cutscene] #k`` -- and the ONLY scene of a field plain
        ``[cutscene]``; the rail and PROBLEMS call it ``scene #k``. One name for one scene in
        this column (the leading label only -- the sentence is the build's own)."""
        if text.startswith("[cutscene] #"):
            return "scene " + text[len("[cutscene] "):]
        if text == "[cutscene]" or text.startswith("[cutscene] "):
            return "scene #0" + text[len("[cutscene]"):]
        return text

    # A staging row says what it is with an ICON, never a glyph: the warning sign paints as a colour emoji on
    # Windows (tests/test_gui_no_emoji.py), and a list row CAN hold a picture. kind -> (icon, ink token, the word
    # a screen reader hears -- the picture carries none). A stall is alert-warn in warn_text (the 4.5 text rung on
    # the list's surface, the ink of the summary's own mark above it); a scene the check could not walk is
    # alert-info in muted -- every row wears one, so their words line up.
    _STAGE_MARKS = {"warn": ("alert-warn", "warn_text", "Warning"),
                    "skipped": ("alert-info", "muted", "Not checked"),
                    "error": ("alert-error", "error_text", "Problem")}   # the PROBLEMS list's rows
    _STAGE_KIND = Qt.ItemDataRole.UserRole + 1     # a row's kind, for the re-tint and the re-size

    def _stage_item(self, text, where, kind, lst=None):
        """One marked row in the staging list (or ``lst``: the PROBLEMS list shares the row)."""
        it = QListWidgetItem(text)
        it.setData(Qt.ItemDataRole.UserRole, where)
        it.setData(self._STAGE_KIND, kind)
        it.setData(Qt.ItemDataRole.AccessibleDescriptionRole, self._STAGE_MARKS[kind][2])
        (lst if lst is not None else self.stage_list).addItem(it)
        self._sync_stage_icons(it)
        return it

    def _sync_stage_icons(self, only=None):
        """Size the staging rows' marks to the capitals' band of the list's OWN font (so they follow the CALIBRE
        dial, as every text mark does: icons.text_icon_px) and tint them from the palette now -- every row, or
        ``only`` the one just added. Run on a new row, on the list's font change and on ``retheme``."""
        lists = ([only.listWidget()] if only is not None else
                 [getattr(self, "stage_list", None), getattr(self, "problems_list", None)])
        for sl in lists:
            if sl is not None:
                self._sync_list_icons(sl, only)

    def _sync_list_icons(self, sl, only):
        px = icons.text_icon_px(sl.font())
        rows = [only] if only is not None else [sl.item(i) for i in range(sl.count())]
        if sl.iconSize() != QSize(px, px):
            sl.setIconSize(QSize(px, px))
            # (every row, defensively: today a new size only ever arrives on the first row or through the list's
            # FontChange, which re-syncs every row already -- but a row sized for another font would be resampled)
            rows = [sl.item(i) for i in range(sl.count())]
        ink = _derive(self.pal)
        for it in rows:
            mark = self._STAGE_MARKS.get(it.data(self._STAGE_KIND))
            if mark is not None:
                # THE SELECTED-MODE PIXMAP IS EXPLICIT (shell._type_icon's law): with Normal alone, Qt's
                # generatedIconPixmap invents the selected row's icon -- 30% toward the app palette's Highlight
                # (the accent) -- and a clicked row's warning went olive, under 3:1 on nord's selection (2.93).
                # The token itself clears 3:1 on selection_bg in all 8 (fenced), so a selected row keeps it.
                it.setIcon(icons.icon(mark[0], ink[mark[1]], px, selected=ink[mark[1]]))

    def _on_stage_item(self, item):
        """A staging row is a door: select its scene and step, and show its stall on the stage
        (scrolled into view from the verdict's own point; the zoom stays the author's)."""
        where = item.data(Qt.ItemDataRole.UserRole)
        if not where or self._raw is None:
            return
        k = where["scene"]
        if k != self._scene:
            self.rail.setCurrentRow(k)             # the rail's own path (a dirty editor refuses)
            if self._scene != k:
                return
        step = where.get("step")
        if step is not None and step != self._selected_step:
            self._on_step_select(step)
        self._sync_stage(asked=True)               # a staging row is a door to the stage
        if "b" in where:
            self.canvas.reveal_verdict(where)

    def _paint_verdicts(self):
        """The stage shows ONE scene, so it paints only that scene's verdicts: another scene's
        stall would land on this scene's step of the same number (a different, fine step)."""
        mine = [r for r in self._verdicts if r.get("scene") == self._scene]
        self.canvas.set_verdicts(mine)
        self.ladder.set_stalls({r["step"]: r["text"] for r in mine if r.get("step") is not None})
        self._mark_rail()                          # a scene with a stall says so in the scene list

    def _restage(self):
        if self._stage_busy:
            self._restage_timer.start()            # let the in-flight run land first
            return
        self.stage_now(warm=True)

    def _reset_stage(self):
        """Field switch / project close: another field's mesh or verdicts must not linger."""
        self._stage_gen += 1
        self._restage_timer.stop()
        self._wmesh = None
        self._stage_armed = False
        self._stage_busy = False
        self.stage_btn.setEnabled(True)
        self._stage_label("Check staging")
        self.stage_note.setText("")
        widgets.set_state(self.stage_note, "")
        self.stage_list.clear()
        self.stage_list.setVisible(False)
        self._verdicts = []
        self._stage_dismissed = None               # another field: nothing was closed over it
        self._floor_for = self._floor_busy = None
        if hasattr(self, "canvas"):
            self.canvas.set_verdicts([])
            self.canvas.set_floor([])

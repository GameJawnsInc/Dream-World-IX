"""The Screenplay tab: a campaign's ``story.toml`` read and edited in the Workspace (studies/story-editor/PLAN.md,
rungs 4 and 5).

The parts:

- **The route** (top band): the scenes as stations along one line, act by act, painted (:class:`RouteStrip`).
  A click picks the scene.
- **The outline** (left): every act with its scenes, the optional ATEs, the path talks and the lines that change,
  filtered by text and by speaker.
- **The centre**, three views of the picked beat: **Read** (the page: staging and every line, as rich text),
  **Lines** and **Details** (the editor, ``screenplayeditor``). Under the outline, Move up / Move down reorder a
  scene within its act, an ATE or talk among its own, or an act.
- **The rooms and the problems** (right): the text standing in the beat's rooms today, and the story lint's
  problems; a problem's click goes to its beat and marks its line.

Feed contract: the shell calls :meth:`ScreenplayDoc.set_campaign` when a campaign opens (and :meth:`clear` when
none is open). That starts the ONE read, on a worker (``screenplayscan.load``: story.toml, its lint, each member
room's text); construction and tab show touch no file. Reload is the user's own re-read. Both shell panes stay
shut on this tab (``panes.TAB_SPECS``): the outline and the room column are its own.

Reviewing (rung 6): under the centre, Keep / Rework / Cut and a note on the picked scene, ATE or talk, saved as
they are made to ``story.review.toml`` (``storyverdicts``: the review page's own keys, so the page starts from them
and its Copy notes text comes back in with Paste notes). The outline shows each verdict and filters by it. Others
write that file while the tab is open (a session leaves its remarks there), so every save goes through
``storyverdicts.update``: the file is read again, what changed there is kept and shown, and the line under the title
says which scenes. Marks a save could not write (the file cannot be read, say) stay in the tab: the next save, Reload
or leaving the project tries again, and leaving without them is asked about.

Editing: every change is :meth:`ScreenplayDoc.edit` -- one ``storyedit`` call on the story in memory, one step of
this doc's OWN undo history (the shell's Undo / Redo land here while the tab is current, as on Trace and Floorplan),
the lint again. Nothing reaches the file until Save (the tab's button, Ctrl+S, or the shell's Save All), which
refuses to write over a story.toml changed outside the tab since it was read unless the author says so. The shell
asks about unsaved edits before a project switch or a close (:meth:`resolve_unsaved`), as it does for the Battle
tab's battle.toml.
"""

from __future__ import annotations

import copy
import os
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, QUrl, Signal
from shiboken6 import isValid as _alive
from PySide6.QtGui import QColor, QDesktopServices, QFontMetricsF, QKeySequence, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
    QPushButton, QScrollArea, QSizePolicy, QSplitter, QStackedLayout, QStackedWidget, QTextBrowser, QToolButton,
    QToolTip, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .. import storyedit, storyfile, storyreview, storyverdicts
from ..editor import model as _model
from ..editor import theme
from . import icons, screenplayscan as scan, widgets
from .screenplayeditor import DetailsEditor, LinesEditor

# The story-file guide on the web (the repo's own docs/STORY_FILES.md): an installed kit carries no docs/ folder,
# so the empty state links here instead of naming a repo path.
STORY_GUIDE_URL = "https://github.com/GameJawnsInc/Dream-World-IX/blob/master/ff9mapkit/docs/STORY_FILES.md"

_KEY = Qt.ItemDataRole.UserRole
_BASE = Qt.ItemDataRole.UserRole + 1           # an outline row's label without its verdict
# The outline's and the room column's default widths, in average characters (a px constant cannot hear the dial):
# the outline fits "S28  Thistlebell" beside two levels of indent; the room column a short NPC line per row.
OUTLINE_CH = 34
ROOMS_CH = 40
OUTLINE_MAX, ROOMS_MAX = 0.24, 0.28            # ...and never more than these shares of the tab's width
HISTORY_CAP = 200                              # undo steps kept (each a whole story: a few hundred lines)
VERDICT_FILTER = (("", "All verdicts"), ("none", "Not marked yet"), ("keep", "Keep"), ("rework", "Rework"),
                  ("cut", "Cut"))
MODES = (("read", "Read", "The scene as a page: staging and every line"),
         ("lines", "Lines", "Edit the scene's lines: who says what, in order"),
         ("details", "Details", "Edit the scene's title, act, start, flags and rooms"))


# --------------------------------------------------------------------------- the route strip
class RouteStrip(QWidget):
    """The scenes as stations on one line, coloured by act. Painted: every size comes from the font, so the
    text dial reaches it (``set_scale`` re-measures). It paints names, never a sentence (the trap table: a
    painted line cannot wrap): an act's title and each scene's id and title, elided to its station."""

    picked = Signal(str)

    def __init__(self, pal, parent=None):
        super().__init__(parent)
        self._pal = theme.derive(dict(pal))
        self._acts: list = []                   # (act_id, title, [(id, title, rooms)])
        self._colors: dict = {}
        self._current = None
        self._hits: list = []                   # (QRectF, scene id)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("The scenes in order")
        self.setAccessibleDescription("Every scene as a station along the story, act by act. "
                                      "Left and right move between them.")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    # metrics, all from the font
    def _m(self):
        fm = QFontMetricsF(self.font())
        ch = fm.averageCharWidth()
        h = fm.height()
        return {"fm": fm, "stop": max(12 * ch, fm.horizontalAdvance("S00") + 2.4 * h), "h": h,
                "r": 0.95 * h, "pad": 0.6 * h}

    def stops(self) -> list:
        return [s[0] for _a, _t, ss in self._acts for s in ss]

    def set_route(self, acts, colors) -> None:
        self._acts = list(acts)
        self._colors = dict(colors)
        if self._current not in self.stops():
            self._current = None
        self.updateGeometry()
        self.adjustSize()
        self.update()

    def set_current(self, sid) -> None:
        self._current = sid if sid in self.stops() else None
        self.update()

    def stop_span(self, sid):
        """``(left, width)`` of ``sid``'s station, from the same metrics paintEvent uses; None if it has none."""
        m = self._m()
        ids = self.stops()
        if sid not in ids:
            return None
        return (m["pad"] + ids.index(sid) * m["stop"], m["stop"])

    def retheme(self, pal) -> None:
        self._pal = theme.derive(dict(pal))
        self.update()

    def set_scale(self, _scale) -> None:
        self.updateGeometry()
        self.adjustSize()
        self.update()

    def sizeHint(self) -> QSize:
        m = self._m()
        n = len(self.stops())
        w = int(m["pad"] * 2 + max(1, n) * m["stop"])
        h = int(m["pad"] * 2 + m["h"] * 1.4 + 2 * m["r"] + m["h"] * 2.6)
        return QSize(w, h)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self._pal
        m = self._m()
        fm, stop, h, r, pad = m["fm"], m["stop"], m["h"], m["r"], m["pad"]
        line_y = pad + h * 1.4 + r
        x = pad
        self._hits = []
        ink, muted, ground = QColor(pal["text"]), QColor(pal["muted"]), QColor(pal["bg"])
        bold = self.font()
        bold.setBold(True)
        for act_id, title, stops in self._acts:
            col = QColor(self._colors.get(act_id, pal["muted"]))
            span = stop * len(stops)
            p.setPen(muted)
            p.setFont(self.font())
            label = f"Act {act_id}. {title}" if act_id else title
            p.drawText(QRectF(x + 4, pad, span - 8, h * 1.2), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       fm.elidedText(label, Qt.TextElideMode.ElideRight, span - 8))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRect(QRectF(x, line_y - h * 0.18, span, h * 0.36))
            for sid, stitle, rooms in stops:
                cx = x + stop / 2
                circle = QRectF(cx - r * 1.25, line_y - r, r * 2.5, r * 2)
                cur = sid == self._current
                # The picked station wears the outline's own "picked" ground in a heavier ring of its act's
                # colour: text on selection_bg is fenced at 4.5 in every palette, where ink on the act colour
                # itself fell to 3.8 on light and solarized-light once that colour came from the palette.
                p.setPen(QPen(col, max(2.0, h * (0.26 if cur else 0.16))))
                p.setBrush(QColor(pal["selection_bg"]) if cur else ground)
                p.drawRoundedRect(circle, r, r)
                p.setPen(QColor(pal["text"]))
                p.setFont(bold)
                p.drawText(circle, Qt.AlignmentFlag.AlignCenter,
                           QFontMetricsF(bold).elidedText(sid, Qt.TextElideMode.ElideRight, circle.width() - 4))
                p.setFont(self.font())
                p.setPen(ink if cur else muted)
                ty = line_y + r + h * 0.2
                p.drawText(QRectF(x + 2, ty, stop - 4, h), Qt.AlignmentFlag.AlignHCenter,
                           fm.elidedText(stitle, Qt.TextElideMode.ElideRight, stop - 4))
                p.setPen(muted)
                p.drawText(QRectF(x + 2, ty + h * 1.15, stop - 4, h), Qt.AlignmentFlag.AlignHCenter,
                           fm.elidedText(rooms, Qt.TextElideMode.ElideRight, stop - 4))
                self._hits.append((QRectF(x, 0, stop, self.height()), sid))
                x += stop
        if self.hasFocus() and self._current:
            for rect, sid in self._hits:
                if sid == self._current:
                    p.setPen(QPen(QColor(pal["focus"]), 2, Qt.PenStyle.DashLine))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRect(rect.adjusted(1, 1, -1, -1))
        p.end()

    def event(self, e):
        if e.type() == QEvent.Type.ToolTip:          # a station's title is elided: the whole of it on hover
            for rect, sid in self._hits:
                if rect.contains(e.position() if hasattr(e, "position") else e.pos()):
                    stop = next(st for _a, _t, ss in self._acts for st in ss if st[0] == sid)
                    QToolTip.showText(e.globalPos(), f"{stop[0]} · {stop[1]}\n{stop[2]}", self)
                    return True
            QToolTip.hideText()
            e.ignore()
            return True
        return super().event(e)

    def mousePressEvent(self, e):
        for rect, sid in self._hits:
            if rect.contains(e.position()):
                self.set_current(sid)
                self.picked.emit(sid)
                return
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        ids = self.stops()
        if ids and e.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            i = ids.index(self._current) if self._current in ids else -1
            i = max(0, min(len(ids) - 1, i + (1 if e.key() == Qt.Key.Key_Right else -1)))
            self.set_current(ids[i])
            self.picked.emit(ids[i])
            return
        super().keyPressEvent(e)


def review_words(got) -> str:
    """What a save of the review (``storyverdicts.update``) has to say in the status line, "" for a plain save. The
    line elides from its end, so what may need a look comes first: not saved, then scenes changed on both sides, then
    what was only taken over from the file."""
    out = []
    if got.refused:
        out.append(f"The review was not saved: {got.refused.rstrip('.')}. "
                   "Your marks stay here: fix the file, then press Reload.")
    out += [f"{b} was marked {v} outside the tab too: your own verdict stands, and both notes are kept."
            for b, v in got.both.items() if v]
    for what, ids in (("Changed here and outside the tab, both kept", [b for b, v in got.both.items() if not v]),
                      ("Changed outside the tab, now shown here", [b for b in got.taken if b in got.review]),
                      ("Removed outside the tab", [b for b in got.taken if b not in got.review])):
        if ids:
            out.append(f"{what}: {', '.join(ids)}.")
    if got.gone:
        out.append("story.review.toml was gone, so the whole review was written again.")
    if got.kept:
        out.append(got.kept)
    return " ".join(out)


# --------------------------------------------------------------------------- the doc
class ScreenplayDoc(QWidget):
    TAGLINE = "Read and edit the campaign's story.toml: its scenes, every line, and what the story lint finds"

    _loaded = Signal(object)                     # (gen, result of screenplayscan.load)

    def __init__(self, pal, *, scale=100, sync=False, reader=None, open_file=None, write_review=None,
                 on_history=None, ask=None, open_url=None):
        super().__init__()
        self._on_history = on_history             # the shell's Undo / Redo re-read our stacks (its toolbar)
        self._asker = ask                         # tests: answers the unsaved / changed-on-disk questions
        self._history: list = []                  # (story before, label) -- this doc's own undo
        self._future: list = []                   # (story, label) -- what Undo took back, for Redo
        self._last_gesture = None                 # a run of typing in one field is one step
        self._baseline = None                     # the story as last read or written: unsaved = differs from it
        self._sig = None                          # the file as last read or written (screenplayscan.file_sig)
        self._mode = "read"
        self.last_error = ""                      # why the last save() failed (the shell's Save All repeats it)
        self.last_note = ""                       # what the last save wants said (comments kept in a .bak)
        self._review: dict = {}                   # story.review.toml: id -> {"verdict", "note"}, as shown here
        self._review_seen: dict = {}              # ...as the file last held it, read or written: a save joins the two
        self._review_refused = ""                 # why the last save of it wrote nothing
        self._review_saved = False                # a save read the file later than the read now running did
        self.pal = theme.derive(dict(pal))
        self._scale = scale
        self._sync = sync                         # tests: read inline, not on a worker
        self._reader = reader or scan.load        # (campaign_path, plan) -> the load result
        self._open_file = open_file or (lambda p: QDesktopServices.openUrl(QUrl.fromLocalFile(str(p))))
        self._open_url = open_url or (lambda u: QDesktopServices.openUrl(QUrl(u)))
        self._write_review = write_review or (lambda path: storyreview.write(path)[0])
        self._campaign = None                     # (path, plan) of the open campaign
        self._gen = 0
        self.result = None                        # the last load's result
        self._current = None                      # (kind, id) shown
        self._hl = None                           # (part, line) marked on the page
        self._loaded.connect(self._on_loaded)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        pages = QWidget()
        root.addWidget(pages, 1)
        self._stack = QStackedLayout(pages)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._guide_page = self._build_guide("noproject")
        self._stack.addWidget(self._guide_page)
        self._content = self._build_content()
        self._stack.addWidget(self._content)
        self._stack.setCurrentWidget(self._guide_page)
        self.guide_state = "noproject"

    # ---- pages ----
    def _build_guide(self, state, note=""):
        glyph = icons.Glyph("clapper", self.pal["muted"], 46)
        if state == "nostory":
            return widgets.empty_state(
                "", "This campaign has no screenplay yet",
                teach="A campaign's screenplay is a story.toml beside its campaign.toml: the acts, the scenes "
                      "and who says what in them, the optional ATEs (Active Time Events — the side scenes "
                      "the player can choose to watch), the conversations along the path and the lines that "
                      "change. Create story.toml writes a starter with one act and one scene to edit here; "
                      "the Story file guide describes everything it can hold.",
                actions=[("Create story.toml", self._create_story), ("Story file guide", self._open_guide),
                         ("Reload", self.reload)], icon_pixmap=glyph)
        if state == "error":
            return widgets.empty_state(
                "", "story.toml could not be read",
                teach=(note or "") + "\n\nFix the file, then press Reload.",
                actions=[("Reload", self.reload), ("Open story.toml", self._open_story)], icon_pixmap=glyph)
        if state == "loading":
            return widgets.empty_state("", "Reading story.toml", teach="One moment.", icon_pixmap=glyph)
        return widgets.empty_state(
            "", "A campaign's screenplay",
            teach="Open a campaign. Its story.toml shows here to read and edit: every scene act by act with its "
                  "staging and lines, the rooms each one plays in, and what the story lint finds.",
            icon_pixmap=glyph)

    def _show_guide(self, state, note=""):
        self.guide_state = state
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
        self.head_title = widgets.role_label("Screenplay", "head")
        head.addWidget(self.head_title)
        self.head_sum = widgets.ElideLabel("")
        head.addWidget(self.head_sum, 1)
        self.save_btn = QPushButton("Save")
        self.save_btn.setToolTip("Write story.toml (Ctrl+S)")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save)
        self.reload_btn = QPushButton("Reload")
        self.reload_btn.setToolTip("Read story.toml and its review again (after they were edited outside the tab)")
        self.reload_btn.clicked.connect(self._reload_asked)
        self.open_btn = QPushButton("Open story.toml")
        self.open_btn.setToolTip("Open the story file in the program your system uses for it")
        self.open_btn.clicked.connect(self._open_story)
        self.review_btn = QPushButton("Review page")
        self.review_btn.setToolTip("Write story-review.html beside story.toml and open it in your browser: "
                                   "the whole screenplay on one page, with keep / rework / cut and notes")
        self.review_btn.clicked.connect(self._review_page)
        for b in (self.save_btn, self.reload_btn, self.open_btn, self.review_btn):
            head.addWidget(b)
        outer.addLayout(head)
        self.note = widgets.ElideLabel("")            # one elided line; ElideLabel wears the caption role itself
        self.note.hide()
        outer.addWidget(self.note)
        self.route = RouteStrip(self.pal)
        self.route.picked.connect(lambda sid: self.show_beat(("scene", sid)))
        self.route_scroll = QScrollArea()
        self.route_scroll.setWidget(self.route)
        self.route_scroll.setWidgetResizable(False)
        self.route_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.route_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.route_scroll.setAccessibleName("The route")
        outer.addWidget(self.route_scroll)
        self.split = QSplitter()
        self.split.setChildrenCollapsible(False)
        # the outline: filter, speaker, tree
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(4)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find in every line")
        self.find.setAccessibleName("Find in every line")
        self.find.textChanged.connect(self._refilter)
        lv.addWidget(self.find)
        self.speaker = QComboBox()
        self.speaker.setAccessibleName("Follow one speaker")
        self.speaker.currentIndexChanged.connect(self._refilter)
        lv.addWidget(self.speaker)
        self.verdict_pick = QComboBox()
        self.verdict_pick.setAccessibleName("Show scenes by their review verdict")
        for data, text in VERDICT_FILTER:
            self.verdict_pick.addItem(text, data)
        self.verdict_pick.currentIndexChanged.connect(self._refilter)
        lv.addWidget(self.verdict_pick)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(max(8, int(1.6 * self.fontMetrics().averageCharWidth())))
        self.tree.setAccessibleName("Screenplay outline")
        self.tree.setAccessibleDescription("Every act with its scenes, the optional ATEs, the conversations "
                                           "along the path, and the lines that change.")
        self.tree.currentItemChanged.connect(self._on_tree)
        lv.addWidget(self.tree, 1)
        mv = QHBoxLayout()
        mv.setSpacing(6)
        self.up_beat = QPushButton("Move up")
        self.up_beat.setToolTip("Move the picked scene up within its act, or the picked act up (Alt+Up)")
        self.up_beat.clicked.connect(lambda: self._move_picked(-1))
        self.down_beat = QPushButton("Move down")
        self.down_beat.setToolTip("Move the picked scene down within its act, or the picked act down (Alt+Down)")
        self.down_beat.clicked.connect(lambda: self._move_picked(1))
        mv.addWidget(self.up_beat)
        mv.addWidget(self.down_beat)
        mv.addStretch(1)
        lv.addLayout(mv)
        for keys, step in (("Alt+Up", -1), ("Alt+Down", 1)):
            QShortcut(QKeySequence(keys), self.tree, activated=lambda st=step: self._move_picked(st),
                      context=Qt.ShortcutContext.WidgetShortcut)
        self.split.addWidget(left)
        # the centre: Read / Lines / Details
        centre = QWidget()
        cv = QVBoxLayout(centre)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(6)
        mrow = QHBoxLayout()
        self.modes = widgets.ToolStrip(MODES, initial="read")
        self.modes.changed.connect(self._set_mode)
        mrow.addWidget(self.modes)
        mrow.addStretch(1)
        cv.addLayout(mrow)
        self.views = QStackedWidget()
        self.page = QTextBrowser()
        self.page.setProperty("role", "page")
        self.page.setOpenLinks(False)
        self.page.setAccessibleName("The scene")
        self.views.addWidget(self.page)
        self.lines_ed = LinesEditor(self)
        self.views.addWidget(self.lines_ed)
        self.details_ed = DetailsEditor(self)
        self.views.addWidget(self.details_ed)
        cv.addWidget(self.views, 1)
        cv.addWidget(self._build_review())
        self.split.addWidget(centre)
        # the rooms + the problems
        right = QSplitter(Qt.Orientation.Vertical)
        right.setChildrenCollapsible(False)
        rooms_box = QWidget()
        rbl = QVBoxLayout(rooms_box)
        rbl.setContentsMargins(0, 0, 0, 0)
        rbl.setSpacing(4)
        rbl.addWidget(widgets.role_label("In these rooms today", "cardtitle"))
        self.rooms = QTextBrowser()
        self.rooms.setProperty("role", "page")
        self.rooms.setOpenLinks(False)
        self.rooms.setAccessibleName("The text standing in the scene's rooms")
        rbl.addWidget(self.rooms, 1)
        right.addWidget(rooms_box)
        probs_box = QWidget()
        pbl = QVBoxLayout(probs_box)
        pbl.setContentsMargins(0, 0, 0, 0)
        pbl.setSpacing(4)
        self.probs_title = widgets.role_label("Problems", "cardtitle")
        pbl.addWidget(self.probs_title)
        self.problems = QListWidget()
        self.problems.setAccessibleName("Story problems")
        self.problems.setAccessibleDescription("What the story lint finds. Pick one to go to its scene.")
        widgets.wrap_rows(self.problems)
        self.problems.currentItemChanged.connect(self._on_problem)
        pbl.addWidget(self.problems, 1)
        right.addWidget(probs_box)
        self.split.addWidget(right)
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setStretchFactor(2, 0)
        outer.addWidget(self.split, 1)
        self._sized = False
        self._user_split = False                  # the author's own drag stands (a squeeze is not a preference,
        self.split.splitterMoved.connect(self._split_moved)   # and a default is not one either)
        self._refresh_timer = QTimer(self)        # typing re-lints when it pauses, not on every key
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(250)
        self._refresh_timer.timeout.connect(self._refresh_lists)
        self._review_timer = QTimer(self)         # a note saves when the typing pauses (and before anything drops it)
        self._review_timer.setSingleShot(True)
        self._review_timer.setInterval(600)
        self._review_timer.timeout.connect(self.flush_review)
        return page

    def _build_review(self):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(QLabel("Verdict"))
        self.verdict_btns = {}
        for key, label, tip in (("keep", "Keep", "Keep it as it is"), ("rework", "Rework", "It needs another pass"),
                                ("cut", "Cut", "Take it out")):
            b = QToolButton()
            b.setObjectName("railSeg")            # the rail's segmented look (hover, checked, focus), no new QSS
            b.setText(label)
            b.setCheckable(True)
            b.setToolTip(tip + " -- press again to clear it. Saved at once to story.review.toml.")
            b.setAccessibleName(f"Verdict: {label}")
            b.clicked.connect(lambda _c=False, k=key: self._on_verdict(k))
            self.verdict_btns[key] = b
            row.addWidget(b)
        row.addStretch(1)
        self.copy_notes_btn = QPushButton("Copy notes")
        self.copy_notes_btn.setToolTip("Copy every verdict and note as one list, as the review page does")
        self.copy_notes_btn.clicked.connect(self._copy_notes)
        self.paste_notes_btn = QPushButton("Paste notes")
        self.paste_notes_btn.setToolTip("Take in notes copied from the review page: what is new here is taken, "
                                        "a scene already marked here keeps its own")
        self.paste_notes_btn.clicked.connect(self._paste_notes)
        row.addWidget(self.copy_notes_btn)
        row.addWidget(self.paste_notes_btn)
        v.addLayout(row)
        self.verdict_note = QLineEdit()
        self.verdict_note.setPlaceholderText("A review note on this scene")
        self.verdict_note.setAccessibleName("Review note")
        self.verdict_note.textEdited.connect(self._on_review_note)
        self.verdict_note.editingFinished.connect(self.flush_review)
        v.addWidget(self.verdict_note)
        self.review_box = box
        return box

    # ---- the feed ----
    def set_campaign(self, path, plan=None) -> None:
        """The shell's feed when a campaign opens: remember it and read its story (on a worker)."""
        self._campaign = (Path(path), plan)
        self._current = None
        self.reload()

    def clear(self) -> None:
        """No campaign is open. (The shell asked about unsaved edits first: :meth:`resolve_unsaved`.)"""
        self.flush_review()
        self._campaign = None
        self._gen += 1
        self.result = None
        self._review, self._review_seen, self._review_refused = {}, {}, ""
        self._current = None
        self._reset_edits(None, None)
        self._show_guide("noproject")

    def _reload_asked(self) -> None:
        """The Reload button: the author's own re-read, which drops edits made here -- so it asks first. (Not about
        review marks no save could write: those stay in the tab through a re-read.)"""
        if self._resolve_story():
            self.reload()

    def reload(self) -> None:
        self.flush_review()                       # a note still typed is saved before the file is read again
        self._review_saved = False
        if not self._campaign:
            self._show_guide("noproject")
            return
        self._gen += 1
        gen = self._gen
        path, plan = self._campaign
        if self._sync:
            self._on_loaded((gen, self._reader(path, plan)))
            return
        if self.result is None:
            self._show_guide("loading")

        def work():
            try:
                res = self._reader(path, plan)
            except Exception as e:                # noqa: BLE001 -- the tab says what went wrong, never dies
                res = {"state": "error", "path": path, "story": None, "problems": [], "rooms": [],
                       "error": f"{type(e).__name__}: {e}"}
            # The doc may be gone by now (its window closed mid-read): a dead doc hears nothing. Both guards, as
            # cutscenedoc's floor read and battledoc's install list do -- the check, and the emit's own refusal.
            if not _alive(self):
                return
            try:
                self._loaded.emit((gen, res))
            except RuntimeError:
                pass

        threading.Thread(target=work, name="screenplay-read", daemon=True).start()

    def _on_loaded(self, payload) -> None:
        gen, res = payload
        if gen != self._gen:
            return                                # a newer read is on its way
        self.flush_review()                       # marked while the file was being read: saved, not dropped by it
        self._take_review(res)
        self.result = res
        self._reset_edits(res.get("story"), res.get("sig"))
        if res["state"] != "ok":
            self._show_guide(res["state"], res.get("error", ""))
            return
        self._populate()
        self._stack.setCurrentWidget(self._content)
        self.guide_state = None
        self.flush_review()                       # marks an earlier save could not write

    def _take_review(self, res) -> None:
        """The review a read brought becomes the tab's -- but on a re-read of the same story the tab keeps its own where
        that is the better one: it saved since the read began (and joined the file's side then), it holds marks no
        save could write, or the read brought none (a broken file)."""
        same = self.result is not None and self.result.get("path") == res.get("path")
        if same and self._review_saved:
            res["review_problems"] = self.result.get("review_problems") or []
            return
        if same and (res["state"] != "ok" or self.review_unsaved()
                     or storyverdicts.unread(res.get("review_problems") or [])):
            return
        got = storyverdicts.taken_over(self._review_seen, res.get("review") or {})
        self._review, self._review_seen = got.review, got.seen
        if not same:                              # another story: what the last one's review had to say is over
            self._review_refused = ""
            self._say("")
        elif got.taken:                           # as after a save: a mark never comes or goes without a word
            self._say(review_words(got))

    # ---- filling it ----
    def _story(self):
        return self.result["story"] if self.result else None

    def _populate(self) -> None:
        self._fill_lists()
        want = self._current if self._current in self._items else next(
            (k for k in self._items if k[0] != "act"), None)
        if want:
            self.show_beat(want)
        if not self._sized and self.isVisible():
            self._size_split_later()

    def _head_text(self) -> str:
        story = self._story()
        n_lines = sum(1 for _ in scan.storyfile.all_lines(story))
        errs = sum(1 for p in self.result["problems"] if p.level == "error")
        title = story["story"].get("title") or "Untitled"
        # unsaved first: the line elides from its end, and at 150 % "unsaved changes" was the part cut off
        return (("Unsaved changes · " if self.has_unsaved() else "")
                + f"{title} · {len(story['scene'])} scenes, {len(story['ate'])} ATEs, {len(story['talk'])} path "
                  f"talks, {n_lines} lines" + (f" · {errs} error(s)" if errs else ""))

    def _update_head(self) -> None:
        if self._story() is None:
            return
        self.head_sum.setText(self._head_text())
        self.save_btn.setEnabled(self.has_unsaved())

    def _fill_lists(self) -> None:
        """Everything but the centre: the head, the route, the speaker filter, the outline (its pick kept) and the
        problems. An edit re-runs this when the typing pauses; the centre, where the author is typing, stays."""
        story = self._story()
        self._update_head()
        self.route.set_route(scan.route(story), scan.act_colors(story, self.pal))
        self.route_scroll.setFixedHeight(self.route.sizeHint().height()
                                         + self.route_scroll.horizontalScrollBar().sizeHint().height())
        keep = self.speaker.currentData()
        self.speaker.blockSignals(True)
        self.speaker.clear()
        self.speaker.addItem("Everyone", "")
        for who, n in scan.all_speakers(story):
            self.speaker.addItem(f"{who} ({n})", who)
        i = self.speaker.findData(keep) if keep else 0
        self.speaker.setCurrentIndex(max(0, i))
        self.speaker.blockSignals(False)
        self.tree.blockSignals(True)
        self.tree.clear()
        self._items = {}
        for gkey, gtitle, rows in scan.outline(story):
            g = QTreeWidgetItem([gtitle])
            if gkey[0] == "act" and gkey[1] is not None:  # an act is picked to rename or move it
                g.setData(0, _KEY, gkey)
                self._items[gkey] = g
            else:
                g.setData(0, _KEY, None)
                g.setFlags(g.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.tree.addTopLevelItem(g)
            for key, label, detail in rows:
                it = QTreeWidgetItem([self._marked_label(key, label)])
                it.setData(0, _KEY, key)
                it.setData(0, _BASE, (label, detail))
                it.setToolTip(0, self._row_tip(key, label, detail))
                g.addChild(it)
                self._items[key] = it
            g.setExpanded(True)
        it = self._items.get(self._current)
        if it is not None:
            self.tree.setCurrentItem(it)
        self.tree.blockSignals(False)
        self.problems.blockSignals(True)
        self.problems.clear()
        for p in self.result["problems"]:
            it = QListWidgetItem(scan.problem_text(p))
            it.setData(_KEY, scan.problem_target(p))
            self.problems.addItem(it)
        for p in self.result.get("review_problems") or []:   # the review file's own: they point at no scene
            it = QListWidgetItem(f"{'Error' if p.level == 'error' else 'Warning'}: {p.text}")
            it.setData(_KEY, None)
            self.problems.addItem(it)
        self.problems.blockSignals(False)
        n = self.problems.count()
        self.probs_title.setText(f"Problems ({n})" if n else "Problems: none")
        self.problems.setVisible(bool(n))         # an empty list is half a column of nothing
        self._fill_verdict_pick()
        self._refilter()
        self._enable_moves()

    def _size_split(self) -> None:
        """The default split, in text units held under a share of the width (at 150% the text-unit widths
        alone took 740 of 1280 px from the page). Not after the author has dragged it: theirs stands."""
        if self._user_split:
            return
        ch = self.fontMetrics().averageCharWidth()
        total = max(self.split.width(), 60 * ch)
        left = int(min(OUTLINE_CH * ch, OUTLINE_MAX * total))
        right = int(min(ROOMS_CH * ch, ROOMS_MAX * total))
        self.split.blockSignals(True)
        self.split.setSizes([left, max(10 * ch, total - left - right), right])
        self.split.blockSignals(False)
        self._sized = self.split.width() > 0

    def _size_split_later(self) -> None:
        """Size the split once the tab is laid out: before its first show the splitter's width is a placeholder,
        and shares of a placeholder made the outline 153 px. Bound to self, so a doc that is gone never runs it."""
        QTimer.singleShot(0, self, self._size_split)

    def _split_moved(self, *_a) -> None:
        self._user_split = True

    def showEvent(self, e):
        super().showEvent(e)
        if not self._sized and self._stack.currentWidget() is self._content:
            self._size_split_later()

    # ---- showing a beat ----
    def show_beat(self, key, hl=None) -> None:
        story = self._story()
        if story is None:
            return
        self._current = key
        self._hl = hl
        kind, bid = key
        rooms = self.result["rooms"]
        colors = scan.speaker_colors(story, self.pal["surface"], self.pal["selection_bg"])
        self.page.document().setDefaultStyleSheet(scan.css(self.pal))
        self.rooms.document().setDefaultStyleSheet(scan.css(self.pal))
        if kind == "changes":
            self.page.setHtml(scan.changes_html(story, rooms))
            names = [c.get("room") for c in story["line_change"] + story["examine_change"]]
            self.rooms.setHtml(scan.room_html(story, rooms, names))
        elif kind == "act":
            self.page.setHtml(scan.act_html(story, bid, rooms))
            names = [r for s in story["scene"] if s.get("act") == bid for r in scan.storyfile.beat_rooms("scene", s)]
            self.rooms.setHtml(scan.room_html(story, rooms, list(dict.fromkeys(names))))
        else:
            beat = scan.find_beat(story, kind, bid)
            if beat is None:
                return
            self.page.setHtml(scan.beat_html(story, kind, beat, colors=colors, rooms=rooms, hl=hl,
                                             hl_color=self.pal["selection_bg"]))
            self.rooms.setHtml(scan.room_html(story, rooms, scan.storyfile.beat_rooms(kind, beat)))
            if hl and hl[1] is not None:
                self.page.scrollToAnchor(scan.line_anchor(hl[0], hl[1]))
        self.route.set_current(bid if kind == "scene" else None)
        span = self.route.stop_span(bid) if kind == "scene" else None
        if span:                                  # the picked station scrolled into view
            left, width = span
            self.route_scroll.ensureVisible(int(left + width / 2), 0, int(width), 0)
        it = self._items.get(key)
        if it is not None and self.tree.currentItem() is not it:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(it)
            self.tree.blockSignals(False)
        if self._mode == "lines":
            self.lines_ed.show_key(key, hl)
        elif self._mode == "details":
            self.details_ed.show_key(key)
        self._enable_moves()
        self._show_review()

    def _set_mode(self, mode) -> None:
        """Read / Lines / Details: the centre shows the picked beat that way."""
        self._mode = mode
        self.views.setCurrentIndex([m[0] for m in MODES].index(mode))
        # The route is the reading overview; editing needs the height. At 150 % in the Workspace's own 1280 x 620 the
        # route band took ~230 px and left Lines one row of list and two of its editor. The outline still navigates.
        self.route_scroll.setVisible(mode == "read")
        if self._current and self._story() is not None:
            self.show_beat(self._current, self._hl)

    def _on_tree(self, cur, _prev) -> None:
        key = cur.data(0, _KEY) if cur is not None else None
        if key:
            self.show_beat(tuple(key))

    def _on_problem(self, cur, _prev) -> None:
        t = cur.data(_KEY) if cur is not None else None
        if not t:
            return
        kind, bid, part, line = t
        self.show_beat((kind, bid), hl=(part, line) if line is not None else None)

    def _refilter(self, *_a) -> None:
        story = self._story()
        if story is None:
            return
        text = self.find.text().strip()
        who = self.speaker.currentData() or ""
        verdict = self.verdict_pick.currentData() or ""
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            shown = 0
            for k in range(g.childCount()):
                it = g.child(k)
                key = tuple(it.data(0, _KEY))
                ok = scan.matches(story, key, text, who) and self._verdict_ok(key, verdict)
                it.setHidden(not ok)
                shown += ok
            g.setHidden(shown == 0 and bool(text or who or verdict))   # an act with no scene yet still shows

    # ---- commands ----
    def _story_path(self):
        if self.result and self.result.get("path"):
            return Path(self.result["path"])
        return scan.storyfile.story_path(self._campaign[0]) if self._campaign else None

    def _open_story(self) -> None:
        p = self._story_path()
        if p is not None and p.is_file():
            self._open_file(p)
        else:
            self._say("There is no story.toml to open yet.")

    def _open_guide(self) -> None:
        self._open_url(STORY_GUIDE_URL)

    def _create_story(self) -> None:
        """The empty state's Create story.toml: a starter beside campaign.toml -- one act and one scene set in the
        campaign's first room, so it lints clean and the Lines / Details views have something to edit. NEVER
        writes over a file: opened exclusive ('x'), so one that appeared since the tab looked is left alone."""
        if not self._campaign:
            return
        path, plan = self._campaign
        p = scan.storyfile.story_path(path)
        if plan is None:
            try:
                from .. import campaign as _campaign
                plan = _campaign.load_campaign(p.with_name("campaign.toml"))
            except Exception:                     # noqa: BLE001 -- a starter without a room is still a start
                plan = None
        members = [m.name for m in (getattr(plan, "members", None) or [])]
        title = (getattr(plan, "name", "") or p.parent.name or "My story")
        story = storyfile.empty(title)
        if members:
            story["act"] = [{"id": "I", "title": "Act one"}]
            story["scene"] = [{"id": "S01", "act": "I", "title": "The first scene", "room": members[0],
                               "lines": [{"narration": "Write the scene here."}]}]
        try:
            with open(p, "x", encoding="utf-8", newline="\n") as fh:
                fh.write(storyfile.dumps(story))
        except FileExistsError:
            self._say("A story.toml is already there; it was left as it is.")
        except OSError as e:                     # the guide page is up, so the content page's note line is hidden
            QMessageBox.warning(self, "Create story.toml", f"story.toml was not written: {e}")
            return
        self.reload()

    def _review_page(self) -> None:
        p = self._story_path()
        if p is None:
            return
        if self.has_unsaved():
            self._say("Save first: the review page is written from story.toml on disk.")
            return
        try:
            out = self._write_review(p)
        except Exception as e:                    # noqa: BLE001 -- said, not raised
            self._say(f"The review page was not written: {e}")
            return
        self._say(f"Wrote {Path(out).name} beside story.toml.")
        self._open_file(out)

    def _say(self, text) -> None:
        self.note.setText(text)
        self.note.setToolTip(text)
        self.note.setVisible(bool(text))

    # ---- theme and text size ----
    def retheme(self, pal) -> None:
        self.pal = theme.derive(dict(pal))
        self.route.retheme(pal)
        if self._story() is not None:
            self.route.set_route(scan.route(self._story()), scan.act_colors(self._story(), self.pal))
            if self._current:
                self.show_beat(self._current, self._hl)
        if self.guide_state:
            self._show_guide(self.guide_state, (self.result or {}).get("error", ""))

    def set_scale(self, scale) -> None:
        self._scale = scale
        self.route.set_scale(scale)
        self.lines_ed.set_scale()                 # its words box is so many lines of its live font
        if self._mode == "details":
            self.details_ed.set_scale()
        self._sized = False                       # the default split is in text units: re-take it
        if self.isVisible() and self._stack.currentWidget() is self._content:
            self._size_split_later()
        if self._story() is not None:
            self.route_scroll.setFixedHeight(self.route.sizeHint().height()
                                             + self.route_scroll.horizontalScrollBar().sizeHint().height())

    # ---- editing (rung 5) ----
    def room_names(self) -> list:
        """Rooms a part or a talk can play in: the campaign's members, then the rooms the story itself declares."""
        story = self._story() or {}
        names = list((self.result or {}).get("members") or [])
        names += [r["name"] for r in story.get("room", []) if isinstance(r.get("name"), str)]
        return list(dict.fromkeys(names))

    def edit(self, label, fn, *, gesture=None) -> bool:
        """Make one change: ``fn(story)`` (a ``storyedit`` call) on the story in memory. One undo step -- or, while
        the same ``gesture`` goes on (typing in one field), the step already open. Refused edits are said, not
        raised, and leave the story as it was. True when the change stands."""
        story = self._story()
        if story is None:
            return False
        coalesce = gesture is not None and gesture == self._last_gesture and bool(self._history)
        before = None if coalesce else copy.deepcopy(story)
        try:
            fn(story)
        except storyedit.EditError as e:
            if before is not None:
                story.clear()
                story.update(before)
            self._say(f"Not changed: {e}.")
            return False
        if before is not None:
            if story == before:
                return True
            self._history.append((before, label))
            del self._history[:-HISTORY_CAP]
        self._last_gesture = gesture
        self._future = []
        self._hl = None                           # a problem's mark is stale once the story moves on
        self._say("")
        self._update_head()
        self._notify_history()
        if gesture is None:
            self._refresh_lists()                 # a structural edit: the outline and route follow at once
        else:
            self._refresh_timer.start()
        return True

    def _refresh_lists(self) -> None:
        self._refresh_timer.stop()
        if self._story() is None:
            return
        self.result["problems"] = scan.relint(self._story(), self.result.get("members"))
        self._fill_lists()
        if self._mode == "read" and self._current:
            self.show_beat(self._current, self._hl)

    def _reset_edits(self, story, sig) -> None:
        self._history, self._future, self._last_gesture = [], [], None
        self._baseline = copy.deepcopy(story) if story is not None else None
        self._sig = sig
        if hasattr(self, "_refresh_timer"):
            self._refresh_timer.stop()
        self._notify_history()
        if hasattr(self, "save_btn"):
            self.save_btn.setEnabled(False)

    def _notify_history(self) -> None:
        if self._on_history is not None:
            self._on_history()

    # the shell's Undo / Redo while this tab is current (shell._local_undo_doc)
    def can_undo(self) -> bool:
        return bool(self._history)

    def can_redo(self) -> bool:
        return bool(self._future)

    def undo_label(self):
        return self._history[-1][1] if self._history else None

    def redo_label(self):
        return self._future[-1][1] if self._future else None

    def on_undo(self):
        if not self._history:
            return None
        before, label = self._history.pop()
        self._future.append((copy.deepcopy(self._story()), label))
        self._restore(before)
        return f"Undone: {label}"

    def on_redo(self):
        if not self._future:
            return None
        after, label = self._future.pop()
        self._history.append((copy.deepcopy(self._story()), label))
        self._restore(after)
        return f"Redone: {label}"

    def _restore(self, story) -> None:
        self.result["story"] = story
        self._last_gesture = None
        self._refresh_lists()
        if self._current and (self._current in self._items or self._current[0] == "changes"):
            self.show_beat(self._current, self._hl)
        self._notify_history()

    # ---- the order of scenes and acts ----
    def _move_target(self):
        key = self._current
        if not key or self._story() is None:
            return None
        if key[0] == "act" or key[0] in storyedit.BEAT_KEYS:
            return key
        return None

    def _can_move(self, step) -> bool:
        key = self._move_target()
        if key is None:
            return False
        story = self._story()
        try:
            if key[0] == "act":
                return storyedit.can_move_act(story, key[1], step)
            return storyedit.can_move_beat(story, key[0], key[1], step)
        except storyedit.EditError:
            return False

    def _enable_moves(self) -> None:
        self.up_beat.setEnabled(self._can_move(-1))
        self.down_beat.setEnabled(self._can_move(1))

    def _move_picked(self, step) -> None:
        if not self._can_move(step):
            return
        kind, bid = self._move_target()
        if kind == "act":
            self.edit("move an act", lambda s: storyedit.move_act(s, bid, step))
        else:
            self.edit(f"move {bid}", lambda s: storyedit.move_beat(s, kind, bid, step))
        self.show_beat(self._current)

    # ---- unsaved, save ----
    def has_unsaved(self) -> bool:
        story = self._story()
        return story is not None and self._baseline is not None and story != self._baseline

    @property
    def path(self):
        return self._story_path()

    def save(self) -> bool:
        """Write story.toml (storyfile.save: the canonical text, refused if it would not read back, a .bak when the
        file held comments). False, and said, when it was not written. A file changed outside the tab since it was
        read is not written over unless the author says so."""
        self.last_error = self.last_note = ""
        story, path = self._story(), self._story_path()
        if story is None or path is None or not self.has_unsaved():
            return True
        if scan.file_sig(path) != self._sig:
            ans = self._ask("changed")
            if ans == "reload":
                self.reload()                     # the file wins; the edits made here are dropped
                return True
            if ans != "overwrite":
                self.last_error = "story.toml was changed outside the tab since it was read -- not written"
                self._say(f"Not saved: {self.last_error}.")
                return False
        try:
            note = storyfile.save(path, story)
        except (_model.SaveRefused, OSError) as e:
            self.last_error = str(e)
            self._say(f"Not saved: {e}")
            return False
        self._baseline = copy.deepcopy(story)
        self._sig = scan.file_sig(path)
        self.last_note = note or ""
        self._say(note or f"Saved {path.name}.")
        self._update_head()
        return True

    def resolve_unsaved(self) -> bool:
        """Before the story is dropped (a project switch, a close): True when it is safe to go on. A review note still
        being typed is saved first and needs no question (it saves itself) -- unless it could not be written."""
        self.flush_review()
        if self.review_unsaved() and self._ask("review") != "leave":
            return False
        return self._resolve_story()

    def _resolve_story(self) -> bool:
        """Save / Discard / Cancel on story.toml's unsaved edits. True when it is safe to drop them."""
        if not self.has_unsaved():
            return True
        ans = self._ask("unsaved")
        if ans == "cancel":
            return False
        return self.save() if ans == "save" else True

    def _ask(self, what) -> str:
        """``"unsaved"``: save / discard / cancel. ``"changed"`` (the file changed outside the tab): overwrite /
        reload / cancel. ``"review"`` (marks the review file did not take): leave / cancel. Headless answers discard,
        cancel and leave, so no test blocks on a modal and nothing is written over."""
        if self._asker is not None:
            return self._asker(what)
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return {"unsaved": "discard", "changed": "cancel", "review": "leave"}[what]
        box = QMessageBox(self)
        if what == "review":
            box.setWindowTitle("Review not saved")
            box.setText("Some verdicts and notes made here are not saved.")
            box.setInformativeText(f"{self._review_refused}\n\nLeave without them? To keep them, cancel, then fix the "
                                   "file and press Reload, or take them along with Copy notes.")
            leave = box.addButton("Leave without them", QMessageBox.ButtonRole.DestructiveRole)
            box.setDefaultButton(box.addButton(QMessageBox.StandardButton.Cancel))
            clicked = widgets.exec_and_free(box, read=box.clickedButton, always=True)
            return "leave" if clicked is leave else "cancel"
        if what == "unsaved":
            box.setWindowTitle("Unsaved changes")
            box.setText("story.toml has unsaved changes.")
            box.setInformativeText("Save them before continuing?")
            box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                   | QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(QMessageBox.StandardButton.Save)
            choice = widgets.exec_and_free(box)
            return {QMessageBox.StandardButton.Save: "save",
                    QMessageBox.StandardButton.Discard: "discard"}.get(choice, "cancel")
        box.setWindowTitle("story.toml changed")
        box.setText("story.toml was changed outside this tab since it was read.")
        box.setInformativeText("Write the tab's story over it, or read it again and lose the edits made here?")
        over = box.addButton("Write over it", QMessageBox.ButtonRole.AcceptRole)
        again = box.addButton("Read it again", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        clicked = widgets.exec_and_free(box, read=box.clickedButton, always=True)   # read before the free
        return "overwrite" if clicked is over else "reload" if clicked is again else "cancel"

    # ---- reviewing (rung 6) ----
    @staticmethod
    def _review_id(key):
        """The review file's key for an outline key: a scene's, ATE's or talk's own id (the review page's too);
        None for an act or the changing lines, which the tab does not mark."""
        return key[1] if key and key[0] in storyedit.BEAT_KEYS else None

    def _marked_label(self, key, label) -> str:
        """``S13  rework · The north gate``: the verdict between the id and the title, so a row cut short for width
        loses the end of its title, never its verdict. (A second column for it squeezed every title to a few
        letters and split the selection in two: snapped, rung 6.)"""
        word = self._verdict_word(key)
        if not word:
            return label
        bid, sep, rest = label.partition("  ")
        return f"{bid}  {word} · {rest}" if sep else f"{label} · {word}"

    def _row_tip(self, key, label, detail) -> str:
        rid = self._review_id(key)
        e = self._review.get(rid) or {} if rid else {}
        review = ""
        if e.get("verdict") or e.get("note"):
            review = "\nReview: " + (e.get("verdict") or "note") + (f" -- {e['note']}" if e.get("note") else "")
        return f"{label}\n{detail}{review}"

    def _verdict_word(self, key) -> str:
        rid = self._review_id(key)
        return ((self._review.get(rid) or {}).get("verdict") or "") if rid else ""

    def _verdict_ok(self, key, want) -> bool:
        if not want:
            return True
        rid = self._review_id(key)
        if rid is None:
            return False
        have = (self._review.get(rid) or {}).get("verdict")
        return have is None if want == "none" else have == want

    def _review_ids(self) -> list:
        story = self._story()
        return [b.get("id") for _k, b in storyfile.beats(story)] if story else []

    def _fill_verdict_pick(self) -> None:
        n = storyverdicts.tally(self._review, self._review_ids())
        for i, (data, text) in enumerate(VERDICT_FILTER):
            count = n[None if data == "none" else data] if data else None
            self.verdict_pick.setItemText(i, text if count is None else f"{text} ({count})")

    def _show_review(self) -> None:
        rid = self._review_id(self._current)
        self.review_box.setVisible(rid is not None)
        if rid is None:
            return
        e = self._review.get(rid) or {}
        for k, b in self.verdict_btns.items():
            b.setChecked(e.get("verdict") == k)
        note, typed = e.get("note") or "", self.verdict_note.text()
        if self.verdict_note.property("rid") != rid:
            self.verdict_note.setText(note)
        elif note != typed and (note.strip() or typed.strip()):   # (a note of blanks is no note, and may be typed on)
            # Not what stands in the field: a remark from the file was joined to it, or the file was read again. It is
            # shown even under the cursor: the next key saves the field's whole text, so a remark left out of it here
            # would be taken out of the file as well. The cursor keeps its place in its line, below the lines above it
            # that are still there.
            *above, line = typed[:self.verdict_note.cursorPosition()].split("\n")
            still = [ln for ln in above if ln in note.split("\n")]
            self.verdict_note.setText(note)
            self.verdict_note.setCursorPosition(sum(len(ln) + 1 for ln in still) + len(line))
        self.verdict_note.setProperty("rid", rid)
        what = {"scene": "scene", "ate": "ATE", "talk": "conversation"}[self._current[0]]
        self.verdict_note.setPlaceholderText(f"A review note on this {what}")

    def _on_verdict(self, verdict) -> None:
        rid = self._review_id(self._current)
        if rid is None:
            return
        cur = (self._review.get(rid) or {}).get("verdict")
        storyverdicts.set_entry(self._review, rid, verdict=None if cur == verdict else verdict)
        self.flush_review()
        self._after_review(rid)

    def _on_review_note(self, text) -> None:
        rid = self.verdict_note.property("rid")
        if not rid:
            return
        storyverdicts.set_entry(self._review, rid, note=text)
        self._review_timer.start()
        self._after_review(rid)

    def _after_review(self, *rids) -> None:
        for key in [(kind, rid) for rid in rids for kind in storyedit.BEAT_KEYS]:
            it = self._items.get(key)
            if it is not None:
                label, detail = it.data(0, _BASE)
                it.setText(0, self._marked_label(key, label))
                it.setToolTip(0, self._row_tip(key, label, detail))
        self._fill_verdict_pick()
        self._show_review()
        if self.verdict_pick.currentData():
            self._refilter()

    def review_unsaved(self) -> bool:
        """Marks here that story.review.toml does not hold: a note still being typed, or a save that wrote nothing."""
        return self._review != self._review_seen

    def flush_review(self) -> str:
        """Save the review now if something in it is not in the file yet: as a verdict is made, when the typing pauses,
        and before the story is dropped or read again. Returns what the save had to say (it is in the status line)."""
        self._review_timer.stop()
        return self._save_review() if self.review_unsaved() else ""

    def _save_review(self) -> str:
        """Write the review, joined with what was written to its file outside the tab since the tab last saw it
        (``storyverdicts.update``), and show and say what came from there."""
        p = self._story_path()
        if p is None or self.result is None or self.result.get("state") != "ok":
            return ""
        got = storyverdicts.update(storyverdicts.review_path(p), self._review_seen, self._review)
        self._review, self._review_seen, self._review_saved = got.review, got.seen, True
        said, before = review_words(got), self._review_refused
        self._review_refused = got.refused
        if got.problems != (self.result.get("review_problems") or []):   # mended by this write, or a new fault
            self.result["review_problems"] = got.problems
            self._fill_lists()
        if got.taken or got.both:
            self._after_review(*got.taken, *got.both)
        if said or before:
            self._say(said)
        return said

    def _copy_notes(self) -> None:
        saved = self.flush_review()
        story = self._story()
        if story is None:
            return
        title = story["story"].get("title") or "Untitled"
        text = storyverdicts.notes_text(title, self._review, self._review_ids())
        QApplication.clipboard().setText(text)
        n = sum(1 for e in self._review.values() if not storyverdicts.empty(e))
        self._say(" ".join(filter(None, (f"Copied {n} verdict(s) and note(s)." if n else
                                         "No verdicts or notes to copy yet.", saved))))

    def _paste_notes(self) -> None:
        incoming = storyverdicts.parse_notes(QApplication.clipboard().text())
        if not incoming:
            self._say("The clipboard holds no review notes: copy them with the review page's Copy notes first.")
            return
        taken, kept = storyverdicts.merge(self._review, incoming)
        said = f"Took {len(taken)} verdict(s) and note(s) from the clipboard."
        if kept:
            said += f" Kept the tab's own on {', '.join(kept)} (they differ)."
        if taken:
            saved = self.flush_review()
            self._fill_lists()
            self._show_review()
            said += f" {saved}" if saved else ""
        self._say(said)


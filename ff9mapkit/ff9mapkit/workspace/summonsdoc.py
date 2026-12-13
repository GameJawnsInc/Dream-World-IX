"""The Summons tab -- look inside a stock summon, recolour it, and view its cast in Blender.

The summon pillar's front door, shaped like the Sounds tab beside it: a browser on the left (every
named battle effect, the summons first) and on the right the selected effect, read out of the user's
own install and decoded IN MEMORY -- the pages ``summon-reskin export-art`` can decode, as pictures;
the palette rows ``summon-reskin scaffold`` declares, as swatches; the camera shots
``summon-rescore read`` prints, as a list with each shot's focal distance and durations.

RECOLOUR (rung 1). Each palette row carries the knobs a ``[[reskin.target]]`` row has. Moving one
rebuilds the spec in memory through the kit's own builder and redraws the pages from the container
that build returned, so the picture is what the spec builds, not a preview of it. *Save* writes an
ordinary ``ef###_reskin.toml`` the CLI reads unchanged, and Plan / Build / Verify / Deploy / Revert
run that same CLI on the saved file through the shell's job runner -- the report in the Output panel
is the CLI's own.

VIEW IN BLENDER (studies/summon-viewing-export, R4). *Export cast* runs ``ff9mapkit summon-view make
--ef N`` through the same job runner: the CLI plays the effect through the user's own effect plugin
(Windows x64) and writes the cast -- the game's camera, the creature where the plugin drew it and the
effect's props with their look (R5) -- as
a view-only ``.glb`` + ``.view.json`` in ITS per-user folder (or the folder chosen here). *Open folder*
shows that folder; Blender's *Import Cast* does the rest. Stop in the Output panel kills the CLI, and
the effect host dies with it (it runs inside the CLI's kill-on-close job, ``sfxhost.child``).

Four laws this surface is built around:

* **No I/O uninvited.** Construction and tab-show touch nothing: the list is the packaged names table,
  and the install is read only when the user picks an effect -- on a worker, one read at a time. The
  cast's folder is computed when an effect is picked and only LOOKED at when Open folder is pressed.
* **Every outside thing arrives through a seam.** ``read_fn`` is the constructor seam for the install
  read and ``sync=True`` runs the worker and the rebuild inline, so a test or a snap can never reach
  this machine's install; ``view_out`` pins the cast's folder, and the dialogs and Explorer are
  ``_ask_*``/``_reveal_folder`` methods a test answers. The Qt-free half is :mod:`.summonscan`.
* **Nothing decoded is written by the tab.** The pictures are built from the container's bytes and live
  in this process; no page, thumbnail or swatch ever becomes a file. The one file this tab writes is the
  spec. The cast is the CLI's own output, written where the CLI's local-only guard allows.
* **The tab adds no gate and bypasses none.** A refusal is the kit's, shown as the kit worded it; every
  job button runs the CLI itself, so nothing here can stage what ``summon-reskin`` would refuse or
  export what ``summon-view`` would refuse. The two checks made here are ``sys.platform`` (the capture
  needs the Windows plugin, so off Windows the export is greyed out and says why) and, when Open folder
  is pressed, whether this effect's ``_cast.glb`` is there to show.
"""
from __future__ import annotations

import dataclasses
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDoubleSpinBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QRadioButton, QScrollArea, QSizePolicy, QSlider, QSplitter,
                               QStackedLayout, QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import config
from . import icons, summonscan, widgets

_DEBOUNCE_MS = 220                               # select -> read: let an arrow-key run settle first
_REBUILD_MS = 40                                 # knob -> rebuild: one build per burst of slider ticks
_KEEP = 4                                        # loaded effects kept in memory (each ~0.5 MB)
_PAL_ROWS = 7                                    # the palette list's cap, in whole rows of its own font
#                                                  (widgets.WholeRowList: re-derived on the dial)
_SWATCH_ICON = QSize(96, 12)                     # a palette row's strip in the list
_TILE_MAX = 256                                  # a page tile is never wider than this (px)
_ACTIONS = ("plan", "build", "verify", "deploy", "revert")
_ZWSP = chr(0x200B)                              # a zero-width space: a line-break opportunity


def _wrappable(path):
    """A path with a break opportunity after every separator, so a long one wraps in a label instead of
    flooring the pane at its whole width."""
    text = str(path)
    for sep in ("\\", "/"):
        text = text.replace(sep, sep + _ZWSP)
    return text


def _view_platform_ok():
    """Whether this machine can CAPTURE a cast: the effect plugin is a Windows x64 DLL.

    Only the cheap ``sys.platform`` test, looked up at call time (a test swaps this name).
    ``sfxhost.stage.platform_refusal()`` is the full check, but it asks ``platform.machine()``, which on
    Windows can run a WMI query -- I/O this tab must not spend uninvited. The CLI makes the full check
    itself when the job runs, and its refusal reaches the Output panel word for word."""
    return sys.platform == "win32"


class _RowsFitTheList(QStyledItemDelegate):
    """Rows exactly as wide as the list, never wider (the Sounds tab's delegate, for the same reason).

    A QListView hands a row its own size hint when that is wider than the viewport, so a long row is
    laid out past the edge and an h-bar appears instead of an elision. A width hint of 1 makes every
    row the viewport's width, so a long one elides."""

    def sizeHint(self, option, index):             # noqa: N802 (Qt override)
        hint = super().sizeHint(option, index)
        hint.setWidth(1)
        return hint


class _FlowLayout(QLayout):
    """Children left to right, wrapping to the next line -- Qt's own flow-layout example.

    The page tiles are a set, not a row: a pane 420px wide holds three, a wide one holds eight, and an
    HBox would floor the pane at their SUM. Height follows width (``heightForWidth``), which a
    widgetResizable scroll area honours."""

    def __init__(self, parent=None, *, spacing=8):
        super().__init__(parent)
        self._items = []
        self._gap = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):                       # noqa: N802 (Qt override)
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):                           # noqa: N802 (Qt override)
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):                           # noqa: N802 (Qt override)
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):                 # noqa: N802 (Qt override)
        return Qt.Orientation(0)

    def hasHeightForWidth(self):                   # noqa: N802 (Qt override)
        return True

    def heightForWidth(self, width):               # noqa: N802 (Qt override)
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):                   # noqa: N802 (Qt override)
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):                            # noqa: N802 (Qt override)
        return self.minimumSize()

    def minimumSize(self):                         # noqa: N802 (Qt override)
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        return size

    def _place(self, rect, move):
        x, y, line = rect.x(), rect.y(), 0
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():
                continue
            hint = it.sizeHint()
            if x > rect.x() and x + hint.width() > rect.right() + 1:
                x, y, line = rect.x(), y + line + self._gap, 0
            if move:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._gap
            line = max(line, hint.height())
        return y + line - rect.y()


def _clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget() is not None:
            it.widget().deleteLater()


def _checker(painter, w, h, pal, cell=8):
    """The ground a cutout shows through: two quiet tones, so a transparent texel reads as a hole
    and never as black paint."""
    a, b = QColor(pal["surface"]), QColor(pal["border"])
    painter.fillRect(0, 0, w, h, a)
    for yy in range(0, h, cell):
        for xx in range((yy // cell % 2) * cell, w, 2 * cell):
            painter.fillRect(xx, yy, cell, cell, b)


def page_image(pv, table=None) -> QImage:
    """One page as a QImage -- indexed through ``table`` (ARGB ints), or its own direct colour."""
    if pv.direct:
        return QImage(pv.rgba, pv.w, pv.h, 4 * pv.w, QImage.Format.Format_RGBA8888).copy()
    img = QImage(pv.indices, pv.w, pv.h, pv.w, QImage.Format.Format_Indexed8).copy()
    tbl = list(table or [])
    img.setColorTable(tbl + [0xFF000000] * (256 - len(tbl)))
    return img


def page_pixmap(pv, table, pal, scale=1) -> QPixmap:
    """The page over the cutout ground, scaled by an INTEGER factor (texels stay square and sharp)."""
    img = page_image(pv, table)
    w, h = pv.w * scale, pv.h * scale
    pm = QPixmap(w, h)
    p = QPainter(pm)
    _checker(p, w, h, pal)
    p.drawImage(QRect(0, 0, w, h), img)
    p.end()
    return pm


def swatch_pixmap(words, pal, *, width, cell_h, per_row=0) -> QPixmap:
    """A palette as a strip (or a grid of ``per_row``): one cell per entry, cutouts left as ground."""
    n = max(1, len(words))
    per_row = per_row or n
    rows = (n + per_row - 1) // per_row
    img = QImage(per_row, rows, QImage.Format.Format_ARGB32)
    img.fill(0)
    for i, argb in enumerate(summonscan.color_table(words)):
        img.setPixel(i % per_row, i // per_row, argb)
    w, h = width, rows * cell_h
    pm = QPixmap(w, h)
    p = QPainter(pm)
    _checker(p, w, h, pal, cell=max(2, cell_h // 2))
    p.drawImage(QRect(0, 0, w, h), img)
    p.end()
    return pm


@dataclasses.dataclass
class _Model:
    """One effect's authored state for this session: its rows and the spec file they belong to."""
    rows: list
    label: str = ""
    path: str = ""
    baseline: list = dataclasses.field(default_factory=list)   # the rows as loaded / opened / saved
    own: set = dataclasses.field(default_factory=set)   # spec paths this session opened or wrote
    src: str = ""      # the spec file the baseline IS (last opened or written); "" = the install scaffold

    @property
    def dirty(self) -> bool:
        """Do the rows say something the baseline (the scaffold, or the spec file) does not?"""
        return [r.key for r in self.rows] != [r.key for r in self.baseline]


class SummonsDoc(QWidget):
    """Browse the stock effects; show the selected one's pages, palettes and camera shots; recolour
    its palettes live and run the ``summon-reskin`` ladder on the saved spec; export its cast for
    Blender (``summon-view make``)."""

    _load_done = Signal(object, object, str, str)    # (effect id, Loaded | None, state, detail)

    def __init__(self, pal, kit_root, *, run=None, problems=None, on_setup=None, on_change=None,
                 read_fn=None, staging=None, from_path=None, view_out=None, was_stopped=None, sync=False,
                 parent=None):
        super().__init__(parent)
        self.pal = pal
        self.kit = str(kit_root)
        self._run = run
        self._problems = problems
        self.on_setup = on_setup
        self._on_change = on_change                # the shell's breadcrumb follows what is shown here
        self._read_fn = read_fn                    # None -> the real install read, resolved at CALL time
        self._staging = staging                    # None -> the CLI's own per-effect staging root
        self._from_path = from_path                # None -> the CLI reads the install (its own default)
        self._view_out = view_out                  # None -> the CLI's own per-user cast folder
        self._view_out_base = view_out             # ...what "Default folder" goes back to
        self._was_stopped = was_stopped            # the shell's "that job was Stopped" (Stop = non-zero)
        self._view_status_ef = None                # the effect the card's report line speaks about
        self._view_job_ef = None                   # the effect whose cast export is running
        self._sync = bool(sync)
        self._rows = None                          # summonscan.effect_rows(), on first show
        self._items = {}                           # effect id -> QListWidgetItem (the current filter)
        self._want = None                          # the effect the user is looking at
        self._loading = None                       # the effect a worker is reading right now
        self._cache = {}                           # effect id -> summonscan.Loaded (most recent last)
        self._loaded = None                        # the Loaded the detail pane shows
        self._models = {}                          # effect id -> _Model (kept for the session)
        self._result = None                        # summonscan.Result of the last rebuild
        self._good = None                          # ...and the last one that BUILT: what the pictures show
        self._tiles = {}                           # page name -> (QLabel, PageView, scale)
        self._tables_now = {}                      # page name -> the ARGB table it is drawn through
        self._pal_items = {}                       # palette name -> QListWidgetItem
        self._pal_words = {}                       # palette name -> the words its list icon shows
        self._preview = []                         # the editor's preview tiles: (QLabel, PageView, scale)
        self._guard = False                        # True while the editor is being filled
        self._spec_dir = ""                        # the folder the last spec was saved to / opened from
        self._job_running = False
        self._state = ("start", "")
        self._load_done.connect(self._finish_load)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._start_load)
        self._rebuild_timer = QTimer(self)
        self._rebuild_timer.setSingleShot(True)
        self._rebuild_timer.setInterval(_REBUILD_MS)
        self._rebuild_timer.timeout.connect(self._rebuild)

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        split = QSplitter()
        root.addWidget(split)
        split.addWidget(self._build_browser())
        self._right = QWidget()
        self._stack = QStackedLayout(self._right)
        self._stack.setContentsMargins(0, 0, 0, 0)
        self._state_page = self._build_state(*self._state)
        self._stack.addWidget(self._state_page)
        self._detail_page = self._build_detail()
        self._stack.addWidget(self._detail_page)
        self._stack.setCurrentWidget(self._state_page)
        split.addWidget(self._right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)
        split.setSizes([300, 680])

    # ------------------------------------------------------------------ the browser (left)
    def _build_browser(self):
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 6, 0)
        self.search = QLineEdit()
        self.search.setAccessibleName("Search effects")
        self.search.setPlaceholderText("Search name or id…")
        self.search.setToolTip("Matches an effect's name or its id — try ramuh, bahamut, 186 or ef211.")
        self.search.textChanged.connect(self._refill)
        lv.addWidget(self.search)
        self.summons_only = QCheckBox("Summons only")
        self.summons_only.setChecked(True)
        self.summons_only.setToolTip("Keep the eidolons' own cinematics. Untick to list every named "
                                     "battle effect — the same tools read all of them.")
        self.summons_only.toggled.connect(self._refill)
        lv.addWidget(self.summons_only)
        self.listw = QListWidget()
        self.listw.setAccessibleName("Stock effects")
        self.listw.setUniformItemSizes(True)
        # elide on the RIGHT: "Bahamut (full)" and "Bahamut (short)" differ in the middle, and a row cut
        # there read "Bahamut (..." twice (snap-caught). The id it loses is in the tooltip and the header.
        self.listw.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.listw.setItemDelegate(_RowsFitTheList(self.listw))
        self.listw.currentItemChanged.connect(self._on_select)
        lv.addWidget(self.listw, 1)
        self.count_lbl = widgets.ElideLabel("", "muted")
        self.count_lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        lv.addWidget(self.count_lbl)
        return left

    def showEvent(self, ev):                       # noqa: N802 (Qt override)
        super().showEvent(ev)
        if self._rows is None:                     # the packaged names table: built on first show
            self._rows = summonscan.effect_rows()
            self._refill()

    def _refill(self, *_a):
        if self._rows is None:
            return
        needle = self.search.text().strip().lower()
        only = self.summons_only.isChecked()
        keep = self._want
        self.listw.blockSignals(True)
        self.listw.clear()
        self._items = {}
        for r in self._rows:
            if only and not r.summon:
                continue
            if needle and not all(t in r.haystack for t in needle.split()):
                continue
            it = QListWidgetItem(r.label)
            it.setData(Qt.ItemDataRole.UserRole, r.id)
            it.setToolTip("%s — effect %d" % (r.raw, r.id))
            self.listw.addItem(it)
            self._items[r.id] = it
        if keep in self._items:
            self.listw.setCurrentItem(self._items[keep])
        self.listw.blockSignals(False)
        n = self.listw.count()
        self.count_lbl.setFullText("%d %s" % (n, ("summon effect" if only else "effect")
                                              + ("" if n == 1 else "s")))

    def select(self, effect):
        """Select one effect by id (widening the filter if it hides it). Returns True if it is listed."""
        effect = int(effect)
        if self._rows is None:
            self._rows = summonscan.effect_rows()
            self._refill()
        if effect not in self._items:
            self.search.clear()
            self.summons_only.setChecked(False)
        it = self._items.get(effect)
        if it is None:
            return False
        self.listw.setCurrentItem(it)
        return True

    def _row(self, effect):
        return next((r for r in (self._rows or []) if r.id == effect), None)

    # ------------------------------------------------------------------ the state page (right)
    def _build_state(self, state, detail):
        """One teaching empty-state per situation; rebuilt per state and per retheme (tinted glyph)."""
        glyph = icons.Glyph("summon", self.pal["muted"], 46)
        if state == "nogame":
            acts = [("Open Setup && health…", self.on_setup) if self.on_setup else None,
                    ("Try again", self.reload)]    # && -- a lone & is eaten as a mnemonic
            return widgets.empty_state("", "FF9 install not found",
                                       teach="A summon is read from your own FF9 install. Point the "
                                             "kit at it in Setup & health, then try again.",
                                       actions=acts, icon_pixmap=glyph)
        if state == "error":
            return widgets.empty_state("", "This effect could not be read",
                                       teach=detail or "Unknown error.",
                                       actions=[("Try again", self.reload)], icon_pixmap=glyph)
        if state == "busy":
            return widgets.empty_state("", detail or "Reading your install…",
                                       teach="The effect's container is read from your install and its "
                                             "pages, palettes and camera are decoded in memory. A few "
                                             "seconds for most effects, up to half a minute for the "
                                             "largest (Ark); nothing is written.",
                                       icon_pixmap=glyph)
        return widgets.empty_state(                # "start" -- the front door
            "", "Look inside a stock summon",
            teach="Pick a summon on the left to see its texture pages, its palettes and its camera "
                  "shots, and to recolour it. The pick reads your FF9 install (a few seconds; longer for "
                  "the largest effects). It only "
                  "reads — nothing in the game is changed and no decoded art is saved anywhere.",
            icon_pixmap=glyph)

    def _show_state(self, state, detail=""):
        self._state = (state, detail)
        old = self._state_page
        self._state_page = self._build_state(state, detail)
        self._stack.addWidget(self._state_page)
        self._stack.setCurrentWidget(self._state_page)
        self._stack.removeWidget(old)
        old.deleteLater()
        self._tell_shell()

    def _tell_shell(self):
        if self._on_change is not None:
            self._on_change()

    # ------------------------------------------------------------------ the detail page (right)
    def _build_detail(self):
        host = QWidget()
        rv = QVBoxLayout(host)
        rv.setContentsMargins(10, 0, 0, 0)
        self.d_title = QLabel("")
        self.d_title.setTextFormat(Qt.TextFormat.PlainText)
        self.d_title.setProperty("role", "head")
        self.d_title.setWordWrap(True)
        rv.addWidget(self.d_title)
        self.d_sub = QLabel("")
        self.d_sub.setTextFormat(Qt.TextFormat.PlainText)
        self.d_sub.setProperty("role", "muted")
        self.d_sub.setWordWrap(True)
        rv.addWidget(self.d_sub)
        rv.addWidget(self._pages_box())
        rv.addWidget(self._palettes_box())
        self.spec_box = self._spec_box()
        rv.addWidget(self.spec_box)
        rv.addWidget(self._camera_box())
        # outside "Spec and build": that card hides for an effect with no palette rows, and every
        # effect's cast can be viewed
        self.view_box = self._view_box()
        rv.addWidget(self.view_box)
        rv.addStretch(1)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        # AsNeeded, not AlwaysOff: under widgetResizable an h-bar forced off does not scroll, it CLIPS
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(host)
        self._scroll = scroll
        return scroll

    def _plain(self, text="", role=""):
        lab = QLabel(text)
        lab.setTextFormat(Qt.TextFormat.PlainText)
        if role:
            lab.setProperty("role", role)
        lab.setWordWrap(True)
        return lab

    @staticmethod
    def _bare(layout_cls=QVBoxLayout, spacing=6):
        """A layout host that does not paint the page colour over its card (exact-class transparent)."""
        w = QWidget()
        w.setStyleSheet(widgets.TRANSPARENT)
        lay = layout_cls(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(spacing)
        return w, lay

    def _pages_box(self):
        box = widgets.section("Texture pages")
        v = box.content_layout
        self.pages_sum = self._plain()
        v.addWidget(self.pages_sum)
        self._tile_host = QWidget()
        self._tile_host.setStyleSheet(widgets.TRANSPARENT)   # a bare QWidget paints the page over the card
        self._tile_flow = _FlowLayout(self._tile_host, spacing=10)
        v.addWidget(self._tile_host)
        self.pages_note = widgets.caption("")
        v.addWidget(self.pages_note)
        return box

    def _palettes_box(self):
        box = widgets.section("Palettes and recolour")
        v = box.content_layout
        self.pal_sum = self._plain()
        v.addWidget(self.pal_sum)
        # one WHOLE row per palette, at most _PAL_ROWS, at every text size (it was a px sum with a guessed
        # chrome, fixed once per load: a cut last row at some rungs, and deaf to the dial until the next load)
        self.pal_list = widgets.WholeRowList(_PAL_ROWS, at_most=True)
        self.pal_list.setAccessibleName("Palette rows")
        self.pal_list.setUniformItemSizes(True)
        self.pal_list.setIconSize(_SWATCH_ICON)
        self.pal_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.pal_list.setItemDelegate(_RowsFitTheList(self.pal_list))
        self.pal_list.currentItemChanged.connect(self._on_palette)
        v.addWidget(self.pal_list)
        self.pal_name = self._plain(role="strong")
        self.pal_name.setProperty("mono", True)
        v.addWidget(self.pal_name)
        self.pal_facts = self._plain(role="muted")
        v.addWidget(self.pal_facts)
        self.pal_why = widgets.caption("")         # why a row is shared / hazardous, in the kit's words
        v.addWidget(self.pal_why)
        self.editor = self._editor()
        v.addWidget(self.editor)
        return box

    def _editor(self):
        """The knobs one ``[[reskin.target]]`` row has, and what they do to the pages it colours."""
        host, v = self._bare()
        self.row_enabled = QCheckBox("In the build")
        self.row_enabled.setToolTip("enabled — off, the row states its intent and splices nothing. A "
                                    "row a gate would refuse starts off.")
        self.row_enabled.toggled.connect(self._on_knob)
        v.addWidget(self.row_enabled)

        grid_host, g = self._bare(QGridLayout, 6)
        g.setColumnStretch(1, 1)
        mode_host, mh = self._bare(QHBoxLayout, 10)
        self.hue_rotate_radio = QRadioButton("Rotate by")
        self.hue_rotate_radio.setToolTip("hue_rotate — a delta in degrees from the palette's own hue.")
        self.hue_to_radio = QRadioButton("Set to")
        self.hue_to_radio.setToolTip("hue_to — the absolute hue the palette's mean hue lands on. The "
                                     "kit requires this form on every writer of a multi-writer cell.")
        self._hue_modes = QButtonGroup(self)
        self._hue_modes.addButton(self.hue_rotate_radio)
        self._hue_modes.addButton(self.hue_to_radio)
        self.hue_rotate_radio.toggled.connect(self._on_mode)
        mh.addWidget(QLabel("Hue"))
        mh.addWidget(self.hue_rotate_radio)
        mh.addWidget(self.hue_to_radio)
        mh.addStretch(1)
        g.addWidget(mode_host, 0, 0, 1, 3)
        self.hue_slider, self.hue_spin = self._knob("summonHue", "Hue, in degrees", -180, 180, 1.0, 1,
                                                    suffix="°", step=1.0)
        g.addWidget(self.hue_slider, 1, 0, 1, 2)
        g.addWidget(self.hue_spin, 1, 2)
        self.sat_slider, self.sat_spin = self._knob("summonSat", "Saturation scale", 0, 200, 0.01, 2,
                                                    prefix="×", step=0.05, top=4.0)
        _l_sat = QLabel("Saturation")
        _l_sat.setBuddy(self.sat_spin)
        g.addWidget(_l_sat, 2, 0)
        g.addWidget(self.sat_slider, 2, 1)
        g.addWidget(self.sat_spin, 2, 2)
        self.val_slider, self.val_spin = self._knob("summonVal", "Value scale", 0, 200, 0.01, 2,
                                                    prefix="×", step=0.05, top=4.0)
        _l_val = QLabel("Value")
        _l_val.setBuddy(self.val_spin)
        g.addWidget(_l_val, 3, 0)
        g.addWidget(self.val_slider, 3, 1)
        g.addWidget(self.val_spin, 3, 2)
        v.addWidget(grid_host)

        ack_host = QWidget()
        ack_host.setStyleSheet(widgets.TRANSPARENT)
        acks = _FlowLayout(ack_host, spacing=14)
        self.ack_shared = QCheckBox("Acknowledge shared")
        self.ack_shared.setToolTip("acknowledge_shared — the kit asks for it before a palette more than "
                                   "one model reads may be recoloured: every piece that reads it moves.")
        self.ack_shared.toggled.connect(self._on_knob)
        acks.addWidget(self.ack_shared)
        self.ack_headroom = QCheckBox("Acknowledge headroom")
        self.ack_headroom.setToolTip("acknowledge_headroom — the kit asks for it before a value above "
                                     "×1 on a row already at 31 of 31: it can only flatten the top.")
        self.ack_headroom.toggled.connect(self._on_knob)
        acks.addWidget(self.ack_headroom)
        v.addWidget(ack_host)

        note_host, nh = self._bare(QHBoxLayout, 8)
        _l_note = QLabel("Note")
        nh.addWidget(_l_note)
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("free text, carried into the spec and its reports")
        _l_note.setBuddy(self.note_edit)
        self.note_edit.editingFinished.connect(self._on_knob)
        nh.addWidget(self.note_edit, 1)
        self.reset_btn = QPushButton("Reset row")
        self.reset_btn.setProperty("role", "quiet")
        self.reset_btn.setToolTip("Put this row back the way `summon-reskin scaffold` writes it.")
        self.reset_btn.clicked.connect(self.reset_row)
        nh.addWidget(self.reset_btn)
        v.addWidget(note_host)

        self.row_measure = widgets.notice("")      # what the build measured on this row, or that
        self.row_measure.setTextFormat(Qt.TextFormat.PlainText)   # the kit refused: a report
        v.addWidget(self.row_measure)
        sw_host, sw = self._bare(QGridLayout, 4)
        sw.setColumnStretch(1, 1)
        self.sw_stock = QLabel()
        self.sw_stock.setAccessibleName("The palette's stock entries")
        self.sw_new = QLabel()
        self.sw_new.setAccessibleName("The palette's entries as built")
        for r, (name, lab) in enumerate((("stock", self.sw_stock), ("built", self.sw_new))):
            tag = QLabel(name)
            tag.setProperty("role", "muted")
            sw.addWidget(tag, r, 0)
            sw.addWidget(lab, r, 1, Qt.AlignmentFlag.AlignLeft)
        v.addWidget(sw_host)
        self.compare_btn = QPushButton("Show stock")
        self.compare_btn.setProperty("role", "quiet")
        self.compare_btn.setCheckable(True)
        self.compare_btn.setToolTip("Flip the pictures below between the stock palette and the one the "
                                    "spec builds.")
        self.compare_btn.toggled.connect(self._paint_preview)
        self.preview_note = self._plain(role="muted")
        prow_host, prow = self._bare(QHBoxLayout, 8)
        prow.addWidget(self.compare_btn)
        prow.addWidget(self.preview_note, 1)
        v.addWidget(prow_host)
        self._preview_host = QWidget()
        self._preview_host.setStyleSheet(widgets.TRANSPARENT)
        self._preview_flow = _FlowLayout(self._preview_host, spacing=10)
        v.addWidget(self._preview_host)
        return host

    def _knob(self, oid, name, lo, hi, unit, decimals, *, prefix="", suffix="", step=1.0, top=None):
        """One slider + spin box pair over the same number. ``unit`` is the value of one slider tick;
        the spin box may run past the slider (``top``) -- the slider is the comfortable range, the box
        is the kit's."""
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setObjectName(oid)                  # carries the reserved focus ring (style.py)
        slider.setAccessibleName(name)
        slider.setRange(lo, hi)
        slider.setMinimumWidth(110)
        spin = QDoubleSpinBox()
        spin.setAccessibleName(name)
        spin.setDecimals(decimals)
        spin.setRange(lo * unit, top if top is not None else hi * unit)
        spin.setSingleStep(step)
        spin.setPrefix(prefix)
        spin.setSuffix(suffix)
        spin.setKeyboardTracking(False)            # one rebuild per committed number, not per keystroke

        def _from_slider(v):
            if self._guard:
                return
            self._guard = True
            spin.setValue(v * unit)
            self._guard = False
            self._on_knob()

        def _from_spin(x):
            if self._guard:
                return
            self._guard = True
            slider.setValue(int(round(x / unit)))  # the slider clamps to its OWN current range
            self._guard = False
            self._on_knob()

        slider.valueChanged.connect(_from_slider)
        spin.valueChanged.connect(_from_spin)
        return slider, spin

    def _spec_box(self):
        box = widgets.section("Spec and build")
        v = box.content_layout
        sha_host, sh = self._bare(QHBoxLayout, 8)
        _l_sha = QLabel("reskin sha256")
        _l_sha.setProperty("role", "muted")
        sh.addWidget(_l_sha)
        self.sha_edit = QLineEdit()
        self.sha_edit.setReadOnly(True)
        self.sha_edit.setProperty("mono", True)
        self.sha_edit.setPlaceholderText("no container: the kit refused this spec")
        self.sha_edit.setToolTip("sha256 of the container this spec builds — the line `summon-reskin "
                                 "plan` prints as `reskin sha256` for the saved file.")
        _l_sha.setBuddy(self.sha_edit)
        sh.addWidget(self.sha_edit, 1)
        v.addWidget(sha_host)
        self.build_note = widgets.notice("")       # the self-check's own header, or the kit's refusal
        self.build_note.setTextFormat(Qt.TextFormat.PlainText)
        v.addWidget(self.build_note)

        path_host, ph = self._bare(QHBoxLayout, 8)
        _l_path = QLabel("Spec file")
        ph.addWidget(_l_path)
        self.spec_edit = QLineEdit()
        self.spec_edit.setPlaceholderText("where to save this effect's _reskin.toml")
        self.spec_edit.setToolTip("An ordinary summon-reskin spec: a hash, guards and your numbers — no "
                                  "game data. The command line reads the same file.")
        _l_path.setBuddy(self.spec_edit)
        self.spec_edit.editingFinished.connect(self._on_path_edited)
        ph.addWidget(self.spec_edit, 1)
        v.addWidget(path_host)
        file_host = QWidget()
        file_host.setStyleSheet(widgets.TRANSPARENT)
        fl = _FlowLayout(file_host, spacing=8)
        self.save_btn = QPushButton("Save spec")
        self.save_btn.clicked.connect(lambda: self.save_spec())
        fl.addWidget(self.save_btn)
        self.save_as_btn = QPushButton("Save as…")
        self.save_as_btn.setProperty("role", "quiet")
        self.save_as_btn.clicked.connect(lambda: self.save_spec(ask=True))
        fl.addWidget(self.save_as_btn)
        self.open_btn = QPushButton("Open spec…")
        self.open_btn.setProperty("role", "quiet")
        self.open_btn.setToolTip("Continue a saved spec for this effect.")
        self.open_btn.clicked.connect(lambda: self.open_spec())
        fl.addWidget(self.open_btn)
        v.addWidget(file_host)
        self.spec_status = widgets.notice("")      # saved / unsaved / why a file was refused -- a report
        self.spec_status.setTextFormat(Qt.TextFormat.PlainText)
        v.addWidget(self.spec_status)

        mod_host, mh = self._bare(QHBoxLayout, 8)
        _l_mod = QLabel("Mod folder")
        mh.addWidget(_l_mod)
        self.mod_edit = QLineEdit()
        self.mod_edit.setPlaceholderText("the kit's own choice ($FF9_MOD_FOLDER, else .ff9deploy.toml, else FF9CustomMap)")
        self.mod_edit.setToolTip("Where Deploy writes the override. Empty leaves the choice to the kit, "
                                 "exactly as on the command line; a folder here is passed as --root.")
        _l_mod.setBuddy(self.mod_edit)
        mh.addWidget(self.mod_edit, 1)
        self.mod_browse_btn = QPushButton("Browse…")
        self.mod_browse_btn.setProperty("role", "quiet")
        self.mod_browse_btn.setAccessibleName("Browse for the mod folder")
        self.mod_browse_btn.clicked.connect(self.browse_mod)
        mh.addWidget(self.mod_browse_btn)
        v.addWidget(mod_host)
        self.rehearse_chk = QCheckBox("Rehearse (dry run)")
        self.rehearse_chk.setChecked(True)
        self.rehearse_chk.setToolTip("On, Deploy stages into a local mirror and touches no mod folder, "
                                     "and Revert undoes that rehearsal. Untick to write the override.")
        v.addWidget(self.rehearse_chk)

        job_host = QWidget()
        job_host.setStyleSheet(widgets.TRANSPARENT)
        jl = _FlowLayout(job_host, spacing=8)
        tips = {"plan": "Resolve every target and print every gate. Writes nothing.",
                "build": "Stage the patched container and its scripts in the kit's local staging folder.",
                "verify": "Re-read what is staged, as bytes, against a fresh rebuild.",
                "deploy": "Write the override into the mod folder through the ledger — or rehearse it.",
                "revert": "Undo exactly what Deploy wrote (the ledger's own script)."}
        self.job_btns = {}
        for action in _ACTIONS:
            b = QPushButton(action.capitalize())
            b.setToolTip(tips[action])
            b.clicked.connect(lambda _=False, a=action: self.run_action(a))
            jl.addWidget(b)
            self.job_btns[action] = b
        v.addWidget(job_host)
        v.addWidget(widgets.caption("Each button saves the spec, then runs the same `ff9mapkit "
                                    "summon-reskin` command on it and prints its whole report in the "
                                    "Output panel. A refusal there is the kit's own, word for word."))
        return box

    def _camera_box(self):
        box = widgets.section("Camera shots")
        v = box.content_layout
        self.cam_sum = self._plain()
        v.addWidget(self.cam_sum)
        self._shot_host = QWidget()
        self._shot_host.setStyleSheet(widgets.TRANSPARENT)
        self._shot_lay = QVBoxLayout(self._shot_host)
        self._shot_lay.setContentsMargins(0, 0, 0, 0)
        self._shot_lay.setSpacing(8)
        v.addWidget(self._shot_host)
        v.addWidget(widgets.caption("A shot's focal distance H is its zoom: a larger H is a longer "
                                    "lens. Ticks and frames are the effect's own clock."))
        return box

    def _view_box(self):
        box = widgets.section("View in Blender")
        v = box.content_layout
        v.addWidget(self._plain("Plays this effect through your own game's effect plugin and writes its "
                                "cast for Blender: the game's camera on every frame, the summoned "
                                "creature wherever the plugin drew it, and the effect's props where it "
                                "drew them, textured, coloured and faded as the game drew them. View "
                                "only: the kit's importers refuse the file, and it stays on this PC."))
        self.view_dest = self._plain("", "muted")
        v.addWidget(self.view_dest)
        host = QWidget()
        host.setStyleSheet(widgets.TRANSPARENT)
        fl = _FlowLayout(host, spacing=8)
        self.view_btn = QPushButton("Export cast")
        self.view_btn.setToolTip("Run `ff9mapkit summon-view make --ef N` for this effect. A capture that "
                                 "still matches is reused; the cast is rewritten.")
        self.view_btn.clicked.connect(lambda: self.run_view())
        fl.addWidget(self.view_btn)
        self.view_open_btn = QPushButton("Open folder")
        self.view_open_btn.setProperty("role", "quiet")
        self.view_open_btn.setToolTip("Show this effect's exported cast in Explorer.")
        self.view_open_btn.clicked.connect(lambda: self.open_view_folder())
        fl.addWidget(self.view_open_btn)
        self.view_folder_btn = QPushButton("Choose folder…")
        self.view_folder_btn.setProperty("role", "quiet")
        self.view_folder_btn.setAccessibleName("Choose the folder the cast is written to")
        self.view_folder_btn.setToolTip("Write the cast somewhere other than the kit's per-user folder "
                                        "(passed as --out). The kit refuses the repo, a mod folder and "
                                        "the install.")
        self.view_folder_btn.clicked.connect(lambda: self.choose_view_folder())
        fl.addWidget(self.view_folder_btn)
        self.view_default_btn = QPushButton("Default folder")
        self.view_default_btn.setProperty("role", "quiet")
        self.view_default_btn.setAccessibleName("Write the cast to the default folder again")
        self.view_default_btn.setToolTip("Go back to the kit's own per-user folder for casts.")
        self.view_default_btn.clicked.connect(lambda: self.use_default_view_folder())
        self.view_default_btn.setVisible(False)    # only after Choose folder… picked another
        fl.addWidget(self.view_default_btn)
        v.addWidget(host)
        self.view_status = widgets.notice("")      # running / exported / why not -- a report
        self.view_status.setTextFormat(Qt.TextFormat.PlainText)
        v.addWidget(self.view_status)
        v.addWidget(widgets.caption("Needs Windows x64 and the game installed. An export can take a "
                                    "minute or two; Stop in the Output panel ends it. Then in Blender, with "
                                    "the FF9 Map Kit add-on (0.9.36 or later for the props' textures): "
                                    "Summon Cast > Import Cast."))
        return box

    # ------------------------------------------------------------------ reading an effect
    def loaded(self):
        return self._loaded

    def _on_select(self, cur, _prev=None):
        if cur is None:
            return
        self._want = int(cur.data(Qt.ItemDataRole.UserRole))
        if self._want in self._cache:
            self._debounce.stop()
            self._show_loaded(self._cache[self._want])
            return
        row = self._row(self._want)
        self._show_state("busy", "Reading %s…" % (row.title if row else "ef%03d" % self._want))
        if self._sync:
            self._start_load()
        else:
            self._debounce.start()

    def reload(self):
        """Read the wanted effect again (the state page's Try again)."""
        if self._want is None:
            return
        self._cache.pop(self._want, None)
        row = self._row(self._want)
        self._show_state("busy", "Reading %s…" % (row.title if row else "ef%03d" % self._want))
        self._start_load()

    def _start_load(self):
        """One read at a time: a pick made while a read is in flight starts when that one lands."""
        if self._want is None or self._want in self._cache or self._loading is not None:
            return
        self._loading = self._want
        if self._sync:
            self._load_worker(self._loading)
            return
        threading.Thread(target=self._load_worker, args=(self._loading,), name="ff9-summon-load",
                         daemon=True).start()

    def _load_worker(self, effect):
        try:
            ld, state, detail = summonscan.load_effect(effect, read_fn=self._read_fn), "", ""
        except config.ConfigError as e:
            ld, state, detail = None, "nogame", str(e)
        except Exception as e:                     # noqa: BLE001 -- surfaced on the GUI thread
            ld, state, detail = None, "error", "%s" % e
        try:
            self._load_done.emit(effect, ld, state, detail)   # RuntimeError-guarded: the doc may be dead
        except RuntimeError:
            pass

    def _finish_load(self, effect, ld, state, detail):
        self._loading = None
        if ld is not None:
            self._cache.pop(effect, None)
            self._cache[effect] = ld
            while len(self._cache) > _KEEP:
                self._cache.pop(next(iter(self._cache)))
        if effect != self._want:                   # the user moved on: read what they want now
            self._start_load()
            return
        if ld is None:
            self._show_state(state, detail)
            return
        self._show_loaded(ld)

    # ------------------------------------------------------------------ showing an effect
    def model(self):
        """The loaded effect's authored state (its rows, its spec path), or None."""
        return self._models.get(self._loaded.effect) if self._loaded is not None else None

    def result(self):
        return self._result

    def _show_loaded(self, ld):
        self._rebuild_timer.stop()
        self._loaded = ld
        if ld.effect not in self._models:
            m = _Model(rows=[dataclasses.replace(r) for r in ld.rows],
                       baseline=[dataclasses.replace(r) for r in ld.rows])
            if self._spec_dir:
                m.path = str(Path(self._spec_dir) / summonscan.default_spec_name(ld.effect))
            self._models[ld.effect] = m
        m = self._models[ld.effect]
        row = self._row(ld.effect)
        self.d_title.setText(row.title if row else "Effect %d" % ld.effect)
        # a zero-width space after each separator: a long install path can wrap instead of flooring
        # the pane at its longest folder name
        where = ld.source or "caller-supplied bytes"
        for sep in ("\\", "/"):
            where = where.replace(sep, sep + "\u200b")
        self.d_sub.setText("ef%03d  ·  %s bytes  ·  sha256 %s…  ·  read from %s"
                           % (ld.effect, format(len(ld.blob), ","), ld.sha256[:12], where))
        self._result = summonscan.build(ld, m.rows, spec_path=m.path, label=m.label) if m.rows else None
        self._good = self._result if (self._result is not None and self._result.built) else None
        self._tables_now = self._tables(ld)
        self._fill_pages(ld)
        self._fill_palettes(ld)
        self._fill_camera(ld)
        self._fill_view(ld)
        self.spec_box.setVisible(bool(m.rows))
        self.spec_edit.setText(m.path)
        self.spec_status.setText("")
        self._show_result()
        self._stack.setCurrentWidget(self._detail_page)
        self._tell_shell()

    def _tables(self, ld):
        """page name -> the ARGB colour table it is drawn through: the CLUT row in the container the
        last spec that built BUILT (the stock one when none has)."""
        blob = self._good.patched if self._good is not None else ld.blob
        return {pv.name: summonscan.color_table(
            summonscan.words_at(blob, pv.clut_offset, pv.clut_entries))
            for pv in ld.pages if not pv.direct}

    def _fill_pages(self, ld):
        _clear(self._tile_flow)
        self._tiles = {}
        for pv in ld.pages:
            scale = 1 if pv.w >= _TILE_MAX else max(1, min(2, _TILE_MAX // (2 * pv.w)))
            tile, tv = self._bare(spacing=2)
            pic = QLabel()
            pic.setPixmap(page_pixmap(pv, self._tables_now.get(pv.name), self.pal, scale))
            pic.setAccessibleName("Texture page %s" % pv.name)
            pic.setToolTip("%s\n%s" % (pv.caption, ("drawn through %s" % pv.palette_name)
                                       if pv.palette_name else "direct colour — no palette"))
            tv.addWidget(pic)
            cap = widgets.ElideLabel(pv.name.removeprefix("cell."), "muted")   # the full name: tooltip
            cap.setFixedWidth(pv.w * scale)
            cap.setToolTip(pic.toolTip())
            tv.addWidget(cap)
            self._tile_flow.addWidget(tile)
            self._tiles[pv.name] = (pic, pv, scale)
        n_c = sum(1 for p in ld.pages if p.kind == "creature")
        n_s = len(ld.pages) - n_c
        self.pages_sum.setText("%d decodable page%s — %d creature, %d scenery cell%s."
                               % (len(ld.pages), "" if len(ld.pages) == 1 else "s", n_c, n_s,
                                  "" if n_s == 1 else "s"))
        note = []
        if ld.refused:
            note.append("%d more scenery cell%s cannot be decoded as a picture (%s): the container "
                        "does not state how they are read. `summon-reskin export-art --ef %d` names "
                        "each one." % (len(ld.refused), "" if len(ld.refused) == 1 else "s",
                                       ld.refused_summary, ld.effect))
        if ld.pages_note:
            note.append(ld.pages_note)
        self.pages_note.setText("  ".join(note))
        self.pages_note.setVisible(bool(note))
        self._tile_host.setVisible(bool(ld.pages))

    def _fill_palettes(self, ld):
        self.pal_list.blockSignals(True)
        self.pal_list.clear()
        self._pal_items, self._pal_words = {}, {}
        for p in ld.palettes:
            it = QListWidgetItem("")
            it.setData(Qt.ItemDataRole.UserRole, p.name)
            self.pal_list.addItem(it)
            self._pal_items[p.name] = it
        self.pal_list.blockSignals(False)
        self._mark_palettes()
        self.pal_list.setVisible(bool(ld.palettes))
        if ld.palettes:
            n_c = sum(1 for p in ld.palettes if p.creature)
            self.pal_sum.setText("%d palette row%s — %d creature, %d scenery. Pick one to recolour it."
                                 % (len(ld.palettes), "" if len(ld.palettes) == 1 else "s", n_c,
                                    len(ld.palettes) - n_c))
            self.pal_list.setCurrentRow(0)
        else:
            self.pal_sum.setText(ld.palettes_note or "This container declares no palette.")
            self._on_palette(None)

    def _built_words(self, p):
        """One palette's words in the container the last spec that built BUILT (stock when none has)."""
        if self._good is not None:
            return summonscan.words_at(self._good.patched, p.offset, p.entries)
        return p.words

    def _target(self, name):
        """The kit's own Target for one row out of the last spec that built (None when none has)."""
        clut = self._good.clut if self._good is not None else None
        return next((t for t in clut.targets if t.pal.name == name), None) if clut is not None else None

    def _mark_palettes(self):
        """Each list row: the palette AS BUILT for its strip, and what state its row is in."""
        ld, m = self._loaded, self.model()
        if ld is None:
            return
        rows = {r.name: r for r in (m.rows if m else [])}
        for p in ld.palettes:
            it = self._pal_items.get(p.name)
            if it is None:
                continue
            words = self._built_words(p)
            if self._pal_words.get(p.name) != words:
                self._pal_words[p.name] = words
                it.setIcon(swatch_pixmap(words, self.pal, width=_SWATCH_ICON.width(),
                                         cell_h=_SWATCH_ICON.height()))
            r, t = rows.get(p.name), self._target(p.name)
            edited = t is not None and t.result is not None and bool(t.result.changed)
            marks = [mk for mk, on in (("recoloured", edited), ("off", r is not None and not r.enabled),
                                       ("shared", p.shared), (p.hazard, bool(p.hazard))) if on]
            it.setText("%s%s" % (p.alias or p.name, ("   · " + " · ".join(marks)) if marks else ""))

    def _current_palette(self):
        ld, cur = self._loaded, self.pal_list.currentItem()
        return ld.palette(cur.data(Qt.ItemDataRole.UserRole)) if (ld and cur is not None) else None

    def _current_row(self):
        p, m = self._current_palette(), self.model()
        return next((r for r in m.rows if r.name == p.name), None) if (p and m) else None

    def _on_palette(self, cur=None, _prev=None):
        p = self._current_palette()
        for wdg in (self.pal_name, self.pal_facts):
            wdg.setVisible(p is not None)
        row = self._current_row()
        self.editor.setVisible(row is not None)
        if p is None:
            self.pal_why.setVisible(False)
            return
        self.pal_name.setText(p.name)
        self.pal_facts.setText(p.facts)
        why = p.shared_reason if (p.shared or p.hazard) else ""
        self.pal_why.setText(why)
        self.pal_why.setVisible(bool(why))
        if row is not None:
            self._fill_editor(p, row)
            self._build_preview(p)
            self._paint_row(p)

    # ------------------------------------------------------------------ the recolour editor
    def _fill_editor(self, p, row):
        """Put one row's numbers on the controls -- guarded, so filling never reads back as an edit."""
        self._guard = True
        try:
            self.row_enabled.setChecked(row.enabled)
            absolute = row.mode == "to"
            (self.hue_to_radio if absolute else self.hue_rotate_radio).setChecked(True)
            self._set_hue_range(absolute)
            hue = row.hue_to if absolute else row.hue_rotate
            self.hue_spin.setValue(hue)
            self.hue_slider.setValue(int(round(hue)))
            for slider, spin, x in ((self.sat_slider, self.sat_spin, row.saturation),
                                    (self.val_slider, self.val_spin, row.value)):
                spin.setValue(x)
                slider.setValue(int(round(min(2.0, x) * 100)))
            self.ack_shared.setChecked(row.ack_shared)
            self.ack_headroom.setChecked(row.ack_headroom)
            self.note_edit.setText(row.note)
            self.note_edit.setCursorPosition(0)
        finally:
            self._guard = False

    def _set_hue_range(self, absolute):
        lo, hi = (0, 360) if absolute else (-180, 180)
        self.hue_slider.setRange(lo, hi)
        self.hue_spin.setRange(lo, hi)

    def _on_mode(self, *_a):
        """Rotate by <-> Set to: the same colour, restated in the other form (the kit's own formula)."""
        if self._guard:
            return
        p, row = self._current_palette(), self._current_row()
        if p is None or row is None:
            return
        absolute = self.hue_to_radio.isChecked()
        if absolute and row.mode != "to":
            # at a zero rotation the absolute form is the row's own mean hue, in full precision: the
            # switch itself must not move a byte
            row.hue_to = p.mean_h if row.hue_rotate == 0.0 else round((p.mean_h + row.hue_rotate) % 360.0, 1)
            row.mode = "to"
        elif not absolute and row.mode != "rotate":
            row.hue_rotate = (0.0 if row.hue_to == p.mean_h
                              else round((row.hue_to - p.mean_h + 180.0) % 360.0 - 180.0, 1))
            row.mode = "rotate"
        self._fill_editor(p, row)
        self._changed()

    def _on_knob(self, *_a):
        """A control moved: read the controls into the row, then rebuild."""
        if self._guard:
            return
        row = self._current_row()
        if row is None:
            return
        row.enabled = self.row_enabled.isChecked()
        hue = float(self.hue_spin.value())
        if row.mode == "to":
            # the box shows one decimal: a row still at its own mean hue stays there in full precision
            if round(row.hue_to, 1) != round(hue, 1):
                row.hue_to = hue
        else:
            row.hue_rotate = round(hue, 1)
        row.saturation = round(float(self.sat_spin.value()), 2)
        row.value = round(float(self.val_spin.value()), 2)
        row.ack_shared = self.ack_shared.isChecked()
        row.ack_headroom = self.ack_headroom.isChecked()
        row.note = self.note_edit.text()
        self._changed()

    def reset_row(self):
        """Put the selected row back the way the scaffold writes it."""
        p, m, ld = self._current_palette(), self.model(), self._loaded
        if p is None or m is None:
            return
        fresh = next((r for r in ld.rows if r.name == p.name), None)
        if fresh is None:
            return
        m.rows = [dataclasses.replace(fresh) if r.name == p.name else r for r in m.rows]
        self._fill_editor(p, self._current_row())
        self._changed()

    def _changed(self):
        if self._sync:
            self._rebuild()
        else:
            self._rebuild_timer.start()

    def _rebuild(self):
        """Build the rows the way `summon-reskin plan` builds the saved file, and redraw from it."""
        ld, m = self._loaded, self.model()
        if ld is None or m is None or not m.rows:
            return
        self._result = summonscan.build(ld, m.rows, spec_path=m.path, label=m.label)
        if self._result.built:                     # a refusal leaves the last built picture up
            self._good = self._result
            tables = self._tables(ld)
            for name, (pic, pv, scale) in self._tiles.items():
                if not pv.direct and tables.get(name) != self._tables_now.get(name):
                    pic.setPixmap(page_pixmap(pv, tables.get(name), self.pal, scale))
            self._tables_now = tables
        self._mark_palettes()
        p = self._current_palette()
        if p is not None:
            self._paint_row(p)
        self._show_result()

    def _show_result(self):
        """The spec card's two status lines: the container's hash, and the self-check or the refusal."""
        res, m = self._result, self.model()
        if res is None or m is None:
            return
        if not res.built:
            self.sha_edit.setText("")
            widgets.set_state(self.build_note, "error")
            self.build_note.setText("REFUSED (%s) — the pictures show the last spec that built.\n%s"
                                    % (res.refusal_kind, res.refusal))
        else:
            self.sha_edit.setText(res.sha_out)
            self.sha_edit.setCursorPosition(0)
            what = ("%d byte%s changed" % (res.changed, "" if res.changed == 1 else "s")
                    if res.changed else "0 bytes changed — the spec is at identity")
            if res.ok:
                widgets.set_state(self.build_note, "")
                self.build_note.setText("%s  ·  %s" % (res.gate_line, what))
            else:
                widgets.set_state(self.build_note, "error")
                self.build_note.setText("%s  ·  %s\nThe self-check FAILS — Build and Deploy will "
                                        "refuse to stage:\n%s"
                                        % (res.gate_line, what, "\n".join(res.failing)))
        self.build_note.setAccessibleName(self.build_note.text())
        self._show_dirty()

    def _show_dirty(self):
        m = self.model()
        if m is None:
            return
        self.save_btn.setText("Save spec *" if m.dirty else "Save spec")
        self.save_btn.setToolTip("These rows have changes that are not saved yet." if m.dirty
                                 else "Write these rows as an ef###_reskin.toml.")

    def _build_preview(self, p):
        """The pages the selected palette colours, big enough to judge (rebuilt per palette)."""
        _clear(self._preview_flow)
        self._preview = []
        ld = self._loaded
        for pv in ld.pages_of(p):
            scale = 2 if pv.w * 2 <= _TILE_MAX else 1
            pic = QLabel()
            pic.setAccessibleName("Recolour preview of %s" % pv.name)
            pic.setToolTip(pv.caption)
            self._preview_flow.addWidget(pic)
            self._preview.append((pic, pv, scale))
        self.compare_btn.setVisible(bool(self._preview))
        self._preview_host.setVisible(bool(self._preview))

    def _paint_row(self, p):
        """Everything about the selected row that follows the build: swatches, measurements, pages."""
        new = self._built_words(p)
        per_row, cell = (32, 6) if p.entries > 16 else (16, 16)
        self.sw_stock.setPixmap(swatch_pixmap(p.words, self.pal, width=320, cell_h=cell,
                                              per_row=per_row))
        self.sw_new.setPixmap(swatch_pixmap(new, self.pal, width=320, cell_h=cell, per_row=per_row))
        t = self._target(p.name)
        r = t.result if t is not None else None
        refused = self._result is not None and not self._result.built
        widgets.set_state(self.row_measure, "error" if refused else "")
        if refused:
            self.row_measure.setText("The kit refuses the spec as it stands, so nothing new was built: "
                                     "the reason is under Spec and build. These pictures are the last "
                                     "spec that built.")
        elif r is not None:
            self.row_measure.setText(
                "as built: mean H %.1f → %.1f, S %.2f → %.2f, V %.2f → %.2f  ·  %d of %d bytes differ"
                "  ·  clipped %d  ·  luma rho %.4f"
                % (r.hue_before, r.hue_after, r.sat_before, r.sat_after, r.val_before, r.val_after,
                   len(r.changed), p.entries * 2, r.clipped, r.luma_rho))
        elif t is not None:
            self.row_measure.setText("off: this row is not in the build, so its palette is stock.")
        else:
            self.row_measure.setText("")
        self.row_measure.setAccessibleName(self.row_measure.text())
        self.row_measure.setVisible(bool(self.row_measure.text()))
        self._paint_preview()

    def _paint_preview(self, *_a):
        p = self._current_palette()
        if p is None:
            return
        stock = self.compare_btn.isChecked()
        table = summonscan.color_table(p.words if stock else self._built_words(p))
        for pic, pv, scale in self._preview:
            pic.setPixmap(page_pixmap(pv, table, self.pal, scale))
        if not self._preview:
            self.preview_note.setText("No decodable page is drawn through this palette, so the "
                                      "swatches are all there is to see of it here.")
        else:
            self.preview_note.setText("showing STOCK" if stock else "showing the build")

    def _fill_camera(self, ld):
        _clear(self._shot_lay)
        self.cam_sum.setText(ld.camera_note or ld.camera_head or "No camera shot is resolved offline.")
        for s in ld.shots:
            block, bv = self._bare(spacing=2)
            bv.addWidget(self._plain(s.head, "strong"))
            bv.addWidget(self._plain("%s\n%s" % (s.focal_line, s.move_line)))
            self._shot_lay.addWidget(block)
        self._shot_host.setVisible(bool(ld.shots))

    def _fill_view(self, ld):
        """Say where this effect's cast goes, and whether this machine can make one. Computes the folder,
        never touches it: the CLI creates it, and Open folder is the only thing that looks."""
        self.view_dest.setText("Writes to %s" % _wrappable(self.view_folder(ld.effect)))
        self._sync_view_buttons()
        # a finished line about ANOTHER effect is not this card's to show (its Open folder would open
        # this effect's folder); a running job's line stays -- it names its effect
        if self._view_status_ef not in (None, ld.effect) and not self._job_running:
            self._say_view("")
        if not _view_platform_ok() and not self.view_status.text():
            self._say_view("Exporting a cast needs Windows x64: it plays the effect through the game's own "
                           "effect plugin. Import Cast in Blender works anywhere.")

    def _say_view(self, text, state="", ef=None):
        """The card's report line; ``ef`` is the effect it speaks about (None: any effect)."""
        widgets.set_state(self.view_status, state)
        self.view_status.setText(text)
        self.view_status.setAccessibleName(text.replace(_ZWSP, ""))
        self._view_status_ef = ef

    def _sync_view_buttons(self):
        """Export cast and the folder choice wait for the one running job; Open folder does not (looking
        does not race a job). Off Windows the card is greyed out whatever the busy state: a finished job
        must not re-enable what the platform disables. Default folder shows only after a choice."""
        ok = _view_platform_ok() and self._loaded is not None
        self.view_btn.setEnabled(ok and not self._job_running)
        self.view_folder_btn.setEnabled(ok and not self._job_running)
        self.view_default_btn.setVisible(self._view_out != self._view_out_base)
        self.view_default_btn.setEnabled(ok and not self._job_running)
        self.view_open_btn.setEnabled(ok)

    # ------------------------------------------------------------------ the spec file
    def _say(self, text, state=""):
        widgets.set_state(self.spec_status, state)
        self.spec_status.setText(text)
        self.spec_status.setAccessibleName(text)

    def _ask_save_path(self, suggested):
        path, _f = QFileDialog.getSaveFileName(self, "Save the reskin spec", suggested,
                                               "Reskin spec (*.toml)")
        return path

    def _ask_open_path(self, start):
        path, _f = QFileDialog.getOpenFileName(self, "Open a reskin spec", start, "Reskin spec (*.toml)")
        return path

    def _ask_drop_rows(self, effect_name, spec_name):
        """Seam: Open would replace recolour rows no Save has written. True = drop them and open."""
        box = QMessageBox(QMessageBox.Icon.Question, "Drop the unsaved recolour?",
                          "%s has recolour changes that are not saved. Opening %s replaces them, and "
                          "they are lost.\n\nOpen it anyway?" % (effect_name, spec_name),
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return widgets.exec_and_free(box) == QMessageBox.StandardButton.Yes

    def _effect_name(self, effect):
        row = self._row(effect)
        return row.title if row else "Effect %d" % effect

    def unsaved_effects(self) -> list:
        """The effects (by name) whose recolour rows say something no Save has written."""
        return [self._effect_name(ef) for ef, m in self._models.items() if m.dirty]

    def has_unsaved(self) -> bool:
        """Recolour rows on any effect this session that Save spec has not written. They live only in
        memory: an Open or a window close dropped them without a word (audit B1)."""
        return any(m.dirty for m in self._models.values())

    def _ask_mod_folder(self):
        return QFileDialog.getExistingDirectory(self, "Mod folder to write the override into")

    def _ask_view_folder(self):
        return QFileDialog.getExistingDirectory(self, "Folder to write the cast into")

    def _reveal_folder(self, path):
        """Show ``path`` in Explorer. Returns False when the desktop would not open it."""
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def browse_mod(self):
        d = self._ask_mod_folder()
        if d:
            self.mod_edit.setText(d)

    def _on_path_edited(self):
        m = self.model()
        if m is not None:
            m.path = self.spec_edit.text().strip()

    def save_spec(self, *, ask=False):
        """Write the rows as an ``ef###_reskin.toml``. Returns the path, or "" when nothing was written
        (no path chosen, a file this session does not own, a failed write) -- each said in the status."""
        ld, m, res = self._loaded, self.model(), self._result
        if ld is None or m is None or res is None:
            return ""
        self._rebuild_timer.stop()
        self._rebuild()                            # the text written is the text of THESE rows
        res = self._result
        path = self.spec_edit.text().strip()
        allowed = set(m.own)
        if ask or not path:
            start = path or str(Path(self._spec_dir or Path.home())
                                / summonscan.default_spec_name(ld.effect))
            path = self._ask_save_path(start)
            if not path:
                return ""
            # the Save dialog asked: replacing it was the user's yes -- for THIS write only. The file is
            # the tab's once the write lands; a failed one leaves it somebody else's (run_action trusts it)
            allowed.add(path)
        refusal = summonscan.overwrite_refusal(path, allowed)
        if refusal:
            self._say(refusal, "error")
            return ""
        try:
            summonscan.save_spec(path, res.text)
        except OSError as e:
            self._say("The spec could not be written — %s" % e, "error")
            return ""
        m.path, m.src, m.baseline = path, path, [dataclasses.replace(r) for r in m.rows]
        m.own.add(path)
        self._spec_dir = str(Path(path).parent)
        self.spec_edit.setText(path)
        self._say("Saved %s%s" % (Path(path).name, "." if res.built else
                                  " — as it stands the kit refuses this spec (see above)."))
        self._show_dirty()
        return path

    def open_spec(self, path=""):
        """Continue a saved spec for the loaded effect. Returns True when its rows were loaded."""
        ld, m = self._loaded, self.model()
        if ld is None or m is None:
            return False
        path = path or self._ask_open_path(self.spec_edit.text().strip() or self._spec_dir
                                           or str(Path.home()))
        if not path:
            return False
        try:
            rows, label = summonscan.read_spec(ld, path)
        except summonscan.SummonScanError as e:
            self._say(str(e), "error")
            return False
        # asked once the file is known to open: only a real replacement may cost the unsaved rows
        if m.dirty and not self._ask_drop_rows(self._effect_name(ld.effect), Path(path).name):
            self._say("Not opened — the unsaved recolour is kept. Save spec first to keep both.")
            return False
        m.rows, m.label, m.path, m.src = rows, label, str(path), str(path)
        m.baseline = [dataclasses.replace(r) for r in rows]
        m.own.add(str(path))
        self._spec_dir = str(Path(path).parent)
        self.spec_edit.setText(str(path))
        p = self._current_palette()
        if p is not None:
            self._fill_editor(p, self._current_row())
        self._rebuild()
        self._say("Opened %s." % Path(path).name)
        return True

    # ------------------------------------------------------------------ the CLI ladder
    def job_argv(self, action, spec_path):
        """The command one button runs: ``ff9mapkit summon-reskin <action> <spec>`` and nothing the
        command line would not take. A rehearsal has its own staging root (the CLI's own law)."""
        ld = self._loaded
        args = ["summon-reskin", action, str(spec_path)]
        rehearse = self.rehearse_chk.isChecked()
        if action != "revert" and self._from_path:
            args += ["--from", str(self._from_path)]
        if action == "deploy":
            mod = self.mod_edit.text().strip()
            if rehearse:
                args.append("--dry-run")
            elif mod:
                args += ["--root", mod]
        if action == "revert" and rehearse:
            from ..summons import reskin as rk
            args += ["--out", str(Path(self._staging or rk.staging_root(ld.effect)) / "dry-run")]
        elif self._staging:
            args += ["--out", str(self._staging)]
        return [sys.executable, "-m", "ff9mapkit", *args]

    def _set_jobs_busy(self, busy):
        """One job at a time across the tab: the five reskin buttons and Export cast share this state."""
        self._job_running = bool(busy)
        for b in self.job_btns.values():
            b.setEnabled(not busy)
        self._sync_view_buttons()

    def run_action(self, action):
        """Save the spec, then run the CLI's own sub-verb on it through the shell's job runner."""
        ld = self._loaded
        if ld is None or self._run is None or self._job_running or action not in _ACTIONS:
            return False
        m = self.model()
        path = self.spec_edit.text().strip()
        # run on the file as it stands only when it IS these rows: clean, and the very file they were
        # opened from or last written to (m.src). Any other path goes through Save (audit B2): another
        # spec this session owns is rewritten with the rows shown, and a file the tab never opened or
        # wrote is refused (the overwrite refusal says why), so nothing runs on a spec it is not showing.
        if (m.dirty or not path or not Path(path).is_file()
                or not summonscan.owns(path, (m.src,) if m.src else ())):
            path = self.save_spec()
            if not path:
                return False
        rehearse = self.rehearse_chk.isChecked()
        # a subject must not say "deploy": the shell's job runner reads that word as a FIELD deploy
        what = {"plan": "plan", "build": "build", "verify": "verify",
                "deploy": "rehearse" if rehearse else "write to the mod folder",
                "revert": "revert the rehearsal" if rehearse else "revert"}[action]
        subject = "Summon reskin — %s ef%03d" % (what, ld.effect)
        nxt = {"plan": "Nothing was written. Build stages the container; Deploy writes it.",
               "build": "Staged in the kit's local staging folder — the Output panel names it.",
               "verify": "",
               "deploy": ("A rehearsal: staged into a local mirror, no mod folder touched. Untick "
                          "Rehearse to write the override." if rehearse else
                          "The override is live on the NEXT cast — no relaunch. Revert undoes exactly "
                          "what this wrote."),
               "revert": ""}[action]
        self._set_jobs_busy(True)

        def _done(code):
            self._set_jobs_busy(False)
            self._say("%s finished — %s" % (action.capitalize(),
                                           {0: "exit 0.", 1: "exit 1: a verdict said no — see the Output "
                                            "panel.", 2: "exit 2: the kit refused — see the Output panel."
                                            }.get(code, "exit %s — see the Output panel." % code)),
                      "" if code == 0 else "error")

        started = self._run(self.job_argv(action, path), cwd=self.kit, subject=subject,
                            ok_headline="%s — done" % subject, ok_next=nxt,
                            fail_hint="See the Output panel — the report there is summon-reskin's own.",
                            on_finished=_done)
        if not started:
            self._set_jobs_busy(False)
            self._say("Another job is running — try again when it finishes.", "warn")
        return bool(started)

    # ------------------------------------------------------------------ view in Blender (summon-view)
    def view_folder(self, effect):
        """Where ``summon-view make --ef effect`` writes the cast: the folder chosen here (``--out``),
        else the CLI's own per-user default. Computed, never created -- the CLI makes it."""
        if self._view_out:
            return Path(self._view_out)
        from ..summons.view import cast           # lazy: the capture/glb modules load on first pick
        return Path(cast.default_out(effect))

    def view_glb(self, effect):
        """The cast file an export of ``effect`` writes: ``<folder>/ef###_r0_player_cast.glb`` (the CLI's
        own naming). Several effects can share a chosen folder, so this -- not the folder -- says whether
        THIS effect was exported."""
        from ..summons.view import cast
        return self.view_folder(effect) / (cast.run_name(effect) + "_cast.glb")

    def view_argv(self, effect):
        """The command Export cast runs: ``ff9mapkit summon-view make --ef N`` and nothing the command
        line would not take. ``--from`` and ``--out`` appear only when a seam or the folder choice sets
        them; a capture that still matches is the CLI's to reuse."""
        args = ["summon-view", "make", "--ef", str(int(effect))]
        if self._from_path:
            args += ["--from", str(self._from_path)]
        if self._view_out:
            args += ["--out", str(self._view_out)]
        return [sys.executable, "-m", "ff9mapkit", *args]

    def run_view(self):
        """Export the shown effect's cast through the shell's job runner. Returns True when it started.

        The effect and its folder are the ones shown at the click: picking another while it runs changes
        nothing about this job. Stop (in the Output panel) kills the CLI; the effect host it started runs
        inside the CLI's kill-on-close job object (``sfxhost.child``), so it dies with it -- proven by
        ``test_sfxhost``'s Stop-path test. The stop flag is read when the job ENDS: the shell resets it
        at each launch, so a read at the click would see the previous job's Stop."""
        ld = self._loaded
        if ld is None or self._run is None or self._job_running or not _view_platform_ok():
            return False
        ef = ld.effect
        folder = self.view_folder(ef)
        # a subject must not say "deploy": the shell's job runner reads that word as a FIELD deploy
        subject = "Summon view — export the ef%03d cast" % ef
        self._set_jobs_busy(True)
        self._view_job_ef = ef
        self._say_view("Exporting ef%03d's cast — the Output panel follows it." % ef, ef=ef)

        def _done(code):
            self._view_job_ef = None
            self._set_jobs_busy(False)
            if code == 0:
                here = self._loaded is not None and self._loaded.effect == ef
                self._say_view(("ef%03d's cast is exported. Open folder, then in Blender: Summon Cast > "
                                "Import Cast on its _cast.glb." % ef) if here else
                               ("ef%03d's cast is exported to %s. In Blender: Summon Cast > Import Cast on "
                                "its _cast.glb." % (ef, _wrappable(folder))), ef=ef)
            elif self._was_stopped is not None and self._was_stopped():
                self._say_view("Stopped — ef%03d's export was ended." % ef, "warn", ef=ef)
            else:
                self._say_view("ef%03d: %s" % (ef, {
                    1: "exit 1: the plugin run did not finish, or a self-check failed — see the Output "
                       "panel.",
                    2: "exit 2: the kit refused (no install, not Windows x64, an unmeasured plugin build, "
                       "or a folder it will not write to) — see the Output panel.",
                }.get(code, "exit %s — see the Output panel." % code)), "error", ef=ef)

        started = self._run(self.view_argv(ef), cwd=self.kit, subject=subject,
                            ok_headline="%s — done" % subject,
                            ok_next="Open the folder from the Summons tab, then in Blender: Summon Cast > "
                                    "Import Cast.",
                            fail_hint="See the Output panel — the report there is summon-view's own.",
                            on_finished=_done)
        if not started:
            self._view_job_ef = None
            self._set_jobs_busy(False)
            self._say_view("Another job is running — try again when it finishes.", "warn", ef=ef)
        return bool(started)

    def choose_view_folder(self):
        """Ask for the folder the cast is written to (passed as ``--out``). Returns True when one was
        chosen. The kit's local-only guard judges it when the job runs, not this tab."""
        d = self._ask_view_folder()
        if not d:
            return False
        self._view_out = str(d)
        if self._loaded is not None:
            self._fill_view(self._loaded)
        return True

    def use_default_view_folder(self):
        """Undo Choose folder…: back to the folder the tab was built with (the CLI's per-user default)."""
        self._view_out = self._view_out_base
        if self._loaded is not None:
            self._fill_view(self._loaded)

    def open_view_folder(self):
        """Show the shown effect's cast folder in Explorer -- the one time this card looks at the disk.
        Returns True when the folder was opened. It opens only when THIS effect's ``_cast.glb`` is there:
        a chosen folder can hold other effects' casts, and always exists (the dialog picks existing ones)."""
        ld = self._loaded
        if ld is None:
            return False
        ef = ld.effect
        if not self.view_glb(ef).is_file():
            if self._view_job_ef == ef:
                self._say_view("Still exporting ef%03d — Open folder shows it once the export finishes."
                               % ef, ef=ef)
            else:
                self._say_view("Nothing exported for ef%03d yet — Export cast first." % ef, "warn", ef=ef)
            return False
        folder = self.view_folder(ef)
        if not self._reveal_folder(folder):
            self._say_view("Could not open %s." % _wrappable(folder), "error", ef=ef)
            return False
        return True

    # ------------------------------------------------------------------ shell hooks
    def hideEvent(self, ev):                       # noqa: N802 (Qt override)
        if self._rebuild_timer.isActive():         # never leave a pending rebuild armed on a hidden tab
            self._rebuild_timer.stop()
            self._rebuild()
        super().hideEvent(ev)

    def crumb_label(self):
        if self._loaded is not None and self._stack.currentWidget() is self._detail_page:
            row = self._row(self._loaded.effect)
            return (row.title if row else "ef%03d" % self._loaded.effect)
        return "browse summons"

    def retheme(self, pal):
        """The cutout ground and the guide glyph are palette-tinted at build time -- redraw them."""
        self.pal = pal
        if self._stack.currentWidget() is self._state_page:
            self._show_state(*self._state)
        elif self._loaded is not None:
            sel = self.pal_list.currentRow()
            status, state = self.spec_status.text(), self.spec_status.property("state") or ""
            self._show_loaded(self._loaded)
            if sel >= 0:
                self.pal_list.setCurrentRow(sel)
            self._say(status, state)

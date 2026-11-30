"""The Summons tab -- look inside a stock summon: its texture pages, its palettes, its camera shots.

The summon pillar's front door, shaped like the Sounds tab beside it: a browser on the left (every
named battle effect, the summons first) and on the right the selected effect, read out of the user's
own install and decoded IN MEMORY -- the pages ``summon-reskin export-art`` can decode, as pictures;
the palette rows ``summon-reskin scaffold`` declares, as swatches; the camera shots
``summon-rescore read`` prints, as a list with each shot's focal distance and durations.

Three laws this surface is built around:

* **No I/O uninvited.** Construction and tab-show touch nothing: the list is the packaged names table,
  and the install is read only when the user picks an effect -- on a worker, one read at a time.
* **Every outside thing arrives through a seam.** ``read_fn`` is the constructor seam for the install
  read and ``sync=True`` runs the worker inline, so a test or a snap can never reach this machine's
  install. The Qt-free half is :mod:`.summonscan`.
* **Nothing decoded is written.** The pictures are built from the container's bytes and live in this
  process; no page, thumbnail or swatch ever becomes a file, so there is nothing to keep out of a repo.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QLayout, QLineEdit, QListWidget,
                               QListWidgetItem, QScrollArea, QSizePolicy, QSplitter, QStackedLayout,
                               QStyledItemDelegate, QVBoxLayout, QWidget)

from .. import config
from . import icons, summonscan, widgets

_DEBOUNCE_MS = 220                               # select -> read: let an arrow-key run settle first
_KEEP = 4                                        # loaded effects kept in memory (each ~0.5 MB)
_PAL_ROWS = 7                                    # the palette list's height cap, in rows
_LIST_CHROME = 5                                 # the QSS well's border(1) + padding(4) per side
_SWATCH_ICON = QSize(96, 12)                     # a palette row's strip in the list
_TILE_MAX = 256                                  # a page tile is never wider than this (px)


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
            hint = it.sizeHint()
            if x > rect.x() and x + hint.width() > rect.right() + 1:
                x, y, line = rect.x(), y + line + self._gap, 0
            if move:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._gap
            line = max(line, hint.height())
        return y + line - rect.y()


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


class SummonsDoc(QWidget):
    """Browse the stock effects; show the selected one's pages, palettes and camera shots."""

    _load_done = Signal(object, object, str, str)    # (effect id, Loaded | None, state, detail)

    def __init__(self, pal, kit_root, *, run=None, problems=None, on_setup=None, read_fn=None,
                 sync=False, parent=None):
        super().__init__(parent)
        self.pal = pal
        self.kit = str(kit_root)
        self._run = run
        self._problems = problems
        self.on_setup = on_setup
        self._read_fn = read_fn                    # None -> the real install read, resolved at CALL time
        self._sync = bool(sync)
        self._rows = None                          # summonscan.effect_rows(), on first show
        self._items = {}                           # effect id -> QListWidgetItem (the current filter)
        self._want = None                          # the effect the user is looking at
        self._loading = None                       # the effect a worker is reading right now
        self._cache = {}                           # effect id -> summonscan.Loaded (most recent last)
        self._loaded = None                        # the Loaded the detail pane shows
        self._tiles = {}                           # page name -> (QLabel, PageView, scale)
        self._pal_items = {}                       # palette name -> QListWidgetItem
        self._state = ("start", "")
        self._load_done.connect(self._finish_load)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._start_load)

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
        glyph = icons.pixmap("summon", self.pal["muted"], 46)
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
                                             "seconds; nothing is written.",
                                       icon_pixmap=glyph)
        return widgets.empty_state(                # "start" -- the front door
            "", "Look inside a stock summon",
            teach="Pick a summon on the left to see its texture pages, its palettes and its camera "
                  "shots. The pick reads your FF9 install (a few seconds). It only reads — nothing in "
                  "the game is changed and no decoded art is saved anywhere.",
            icon_pixmap=glyph)

    def _show_state(self, state, detail=""):
        self._state = (state, detail)
        old = self._state_page
        self._state_page = self._build_state(state, detail)
        self._stack.addWidget(self._state_page)
        self._stack.setCurrentWidget(self._state_page)
        self._stack.removeWidget(old)
        old.deleteLater()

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
        rv.addWidget(self._camera_box())
        rv.addStretch(1)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        # AsNeeded, not AlwaysOff: under widgetResizable an h-bar forced off does not scroll, it CLIPS
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(host)
        self._scroll = scroll
        return scroll

    def _pages_box(self):
        box = widgets.section("Texture pages")
        v = box.content_layout
        self.pages_sum = QLabel("")
        self.pages_sum.setTextFormat(Qt.TextFormat.PlainText)
        self.pages_sum.setWordWrap(True)
        v.addWidget(self.pages_sum)
        self._tile_host = QWidget()
        self._tile_host.setStyleSheet(widgets.TRANSPARENT)   # a bare QWidget paints the page over the card
        self._tile_flow = _FlowLayout(self._tile_host, spacing=10)
        v.addWidget(self._tile_host)
        self.pages_note = widgets.caption("")
        v.addWidget(self.pages_note)
        return box

    def _palettes_box(self):
        box = widgets.section("Palettes")
        v = box.content_layout
        self.pal_sum = QLabel("")
        self.pal_sum.setTextFormat(Qt.TextFormat.PlainText)
        self.pal_sum.setWordWrap(True)
        v.addWidget(self.pal_sum)
        self.pal_list = QListWidget()
        self.pal_list.setAccessibleName("Palette rows")
        self.pal_list.setUniformItemSizes(True)
        self.pal_list.setIconSize(_SWATCH_ICON)
        self.pal_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.pal_list.setItemDelegate(_RowsFitTheList(self.pal_list))
        self.pal_list.currentItemChanged.connect(self._on_palette)
        v.addWidget(self.pal_list)
        self.pal_name = QLabel("")
        self.pal_name.setTextFormat(Qt.TextFormat.PlainText)
        self.pal_name.setProperty("role", "strong")
        self.pal_name.setProperty("mono", True)
        self.pal_name.setWordWrap(True)
        v.addWidget(self.pal_name)
        self.pal_facts = QLabel("")
        self.pal_facts.setTextFormat(Qt.TextFormat.PlainText)
        self.pal_facts.setProperty("role", "muted")
        self.pal_facts.setWordWrap(True)
        v.addWidget(self.pal_facts)
        self.pal_swatch = QLabel("")
        self.pal_swatch.setAccessibleName("The selected palette's entries")
        v.addWidget(self.pal_swatch)
        self.pal_why = widgets.caption("")         # why a row is shared / hazardous, in the kit's words
        v.addWidget(self.pal_why)
        return box

    def _camera_box(self):
        box = widgets.section("Camera shots")
        v = box.content_layout
        self.cam_sum = QLabel("")
        self.cam_sum.setTextFormat(Qt.TextFormat.PlainText)
        self.cam_sum.setWordWrap(True)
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
    def _show_loaded(self, ld):
        self._loaded = ld
        row = self._row(ld.effect)
        self.d_title.setText(row.title if row else "Effect %d" % ld.effect)
        self.d_sub.setText("ef%03d  ·  %s bytes  ·  sha256 %s…  ·  read from %s"
                           % (ld.effect, format(len(ld.blob), ","), ld.sha256[:12],
                              ld.source or "caller-supplied bytes"))
        self._fill_pages(ld)
        self._fill_palettes(ld)
        self._fill_camera(ld)
        self._stack.setCurrentWidget(self._detail_page)

    def _tables(self, ld):
        """page name -> the ARGB colour table it is drawn through (the container's own CLUT row)."""
        out = {}
        for pv in ld.pages:
            if not pv.direct:
                out[pv.name] = summonscan.color_table(
                    summonscan.words_at(ld.blob, pv.clut_offset, pv.clut_entries))
        return out

    def _fill_pages(self, ld):
        while self._tile_flow.count():
            it = self._tile_flow.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        self._tiles = {}
        tables = self._tables(ld)
        for pv in ld.pages:
            scale = 1 if pv.w >= _TILE_MAX else max(1, min(2, _TILE_MAX // (2 * pv.w)))
            tile = QWidget()
            tile.setStyleSheet(widgets.TRANSPARENT)
            tv = QVBoxLayout(tile)
            tv.setContentsMargins(0, 0, 0, 0)
            tv.setSpacing(2)
            pic = QLabel()
            pic.setPixmap(page_pixmap(pv, tables.get(pv.name), self.pal, scale))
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
        self._pal_items = {}
        for p in ld.palettes:
            it = QListWidgetItem(self._palette_label(p))
            it.setData(Qt.ItemDataRole.UserRole, p.name)
            it.setIcon(swatch_pixmap(p.words, self.pal, width=_SWATCH_ICON.width(),
                                     cell_h=_SWATCH_ICON.height()))
            self.pal_list.addItem(it)
            self._pal_items[p.name] = it
        self.pal_list.blockSignals(False)
        rows = min(_PAL_ROWS, max(1, len(ld.palettes)))
        self.pal_list.setFixedHeight(rows * max(18, self.pal_list.sizeHintForRow(0))
                                     + 2 * _LIST_CHROME + 2)
        self.pal_list.setVisible(bool(ld.palettes))
        if ld.palettes:
            n_c = sum(1 for p in ld.palettes if p.creature)
            self.pal_sum.setText("%d palette row%s — %d creature, %d scenery."
                                 % (len(ld.palettes), "" if len(ld.palettes) == 1 else "s", n_c,
                                    len(ld.palettes) - n_c))
            self.pal_list.setCurrentRow(0)
        else:
            self.pal_sum.setText(ld.palettes_note or "This container declares no palette.")
            self._on_palette(None)

    @staticmethod
    def _palette_label(p):
        marks = [m for m, on in (("shared", p.shared), (p.hazard, bool(p.hazard))) if on]
        return "%s%s" % (p.alias or p.name, ("   · " + " · ".join(marks)) if marks else "")

    def _on_palette(self, cur, _prev=None):
        ld = self._loaded
        p = ld.palette(cur.data(Qt.ItemDataRole.UserRole)) if (ld and cur is not None) else None
        for wdg in (self.pal_name, self.pal_facts, self.pal_swatch):
            wdg.setVisible(p is not None)
        if p is None:
            self.pal_why.setVisible(False)
            return
        self.pal_name.setText(p.name)
        self.pal_facts.setText(p.facts)
        per_row = 32 if p.entries > 16 else 16
        self.pal_swatch.setPixmap(swatch_pixmap(p.words, self.pal, width=per_row * 10,
                                                cell_h=10 if p.entries > 16 else 20, per_row=per_row))
        why = p.shared_reason if (p.shared or p.hazard) else ""
        self.pal_why.setText(why)
        self.pal_why.setVisible(bool(why))

    def _fill_camera(self, ld):
        while self._shot_lay.count():
            it = self._shot_lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        self.cam_sum.setText(ld.camera_note or ld.camera_head or "No camera shot is resolved offline.")
        for s in ld.shots:
            head = QLabel(s.head)
            head.setTextFormat(Qt.TextFormat.PlainText)
            head.setProperty("role", "strong")
            head.setWordWrap(True)
            body = QLabel("%s\n%s" % (s.focal_line, s.move_line))
            body.setTextFormat(Qt.TextFormat.PlainText)
            body.setWordWrap(True)
            block = QWidget()
            block.setStyleSheet(widgets.TRANSPARENT)
            bv = QVBoxLayout(block)
            bv.setContentsMargins(0, 0, 0, 0)
            bv.setSpacing(2)
            bv.addWidget(head)
            bv.addWidget(body)
            self._shot_lay.addWidget(block)
        self._shot_host.setVisible(bool(ld.shots))

    # ------------------------------------------------------------------ shell hooks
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
            self._show_loaded(self._loaded)
            if sel >= 0:
                self.pal_list.setCurrentRow(sel)

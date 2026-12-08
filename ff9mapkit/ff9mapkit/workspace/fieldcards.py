"""The field card picker -- FF9's ~818 real fields as background-art cards, categorized by REGION.

The sibling of :mod:`.modelcards`, for the other visual search: choosing a fork donor. Text rows
(``Find…``'s picker) identify a field by name; recognizing "the room I mean" is a VISUAL job, so this
dialog shows every real field as a card of its actual pre-rendered background, with a REGION list on
the left (Prima Vista, A. Castle, Alexandria, … -- derived from the field names' place prefix, ordered
by first field id = rough story order) dividing the catalog into the game's places.

Art comes through the SHARED field :class:`~.thumbs.ThumbService` (the same composites the campaign
Map and Inspector show): warm disk cache answers instantly; cold composites render on the worker ONLY
for the cards actually in view (scroll-driven, debounced -- a composite is seconds each, and the
first-ever render also builds the field index, so flooding the queue is never acceptable). A machine
without the install degrades to labeled cards with no art.

**Render all field art** is the explicit way to ask for everything: it queues every field on the
service's BULK lane (behind any card scrolled into view), keeps going after the dialog closes, and
the same button reads "Stop rendering (N to go)" while it runs -- here or in the next dialog opened.

Icons are FILE-BACKED (``QIcon(path)``): Qt decodes a PNG when its card is first painted, so a fully
warm cache costs the open a stat per field, not ~3s of GUI-thread decodes. Closing the dialog DELETES
it -- every call site parents it to a long-lived widget, so each popup used to live on for the whole
session, holding its decoded art and still answering every render that landed.

Entry points: the Import tab's **Cards…** (fills the source id) and the realfield picker's
**Card view…** (answers the picker). ``result`` is the field id as a string.
"""
from __future__ import annotations

import math
from typing import NamedTuple

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QLabel, QListView, QListWidget,
                               QPushButton, QSplitter, QVBoxLayout, QWidget)

from .. import infohub
from . import thumbs as thumbs_mod, widgets
from .modelcards import ArtBoxDelegate

CARD_W, CARD_H = 168, 118                       # card art size (px; the 360px cache PNG scales down)
_CARD_MARGIN_W = 18                             # a card cell's width beyond its art (px, like the art)
_VISIBLE_BATCH = 40                             # max cold composites enqueued per scroll settle (seconds EACH)
_SCROLL_MS = 150
_KEY = "fieldcards:"                            # the ThumbService member-key namespace this dialog owns
_RENDER_ALL = "Render all field art"
_RENDERING_WIDEST = "Stop rendering (888 to go)"   # 818 fields: three digits at most


class FieldEntry(NamedTuple):
    """One real field: ``region`` is the place prefix of its human name ('Prima Vista/Cargo Room')."""
    id: int
    region: str
    room: str
    name: str
    summary: str


def field_entries() -> list:
    """Every real field as a :class:`FieldEntry` (the ``realfield`` Info-Hub kind -- baked, offline)."""
    out = []
    for e in infohub.browse("", kinds=["realfield"], limit=None):
        region, _sep, room = e.name.partition("/")
        out.append(FieldEntry(int(e.ident), region, room or e.name, e.name, e.summary))
    return out


def regions_of(entries) -> list:
    """``[(region, count)]`` ordered by each region's FIRST field id -- roughly story order."""
    firsts, counts = {}, {}
    for e in entries:
        firsts.setdefault(e.region, e.id)
        firsts[e.region] = min(firsts[e.region], e.id)
        counts[e.region] = counts.get(e.region, 0) + 1
    return [(r, counts[r]) for r in sorted(firsts, key=firsts.get)]


class FieldCardPicker(QDialog):
    """A modal region-divided card grid over the real fields; ``result`` is the field id (str) or None.

    ``place_members`` (optional, ``{real field id -> open member name}``) marks the rooms the OPEN
    project already forks: their cards enable **Place content on this field**, which sets
    ``place_member`` and accepts — the click-authoring entry point (studies/click-authoring §5,
    call site 2) from where the author already is, instead of forking the same room twice."""

    def __init__(self, parent, palette, field_thumbs, *, initial="", place_members=None):
        super().__init__(parent)
        self.setWindowTitle("Pick a real field")
        self.pal = palette
        self.thumbs = field_thumbs
        self.result = None
        self.place_member = None                 # set by the Place button (an open member name)
        self._place_members = {int(k): v for k, v in (place_members or {}).items()}
        self.place_btn = None                    # built with the button bar below (guards _describe)
        self._all = field_entries()
        self._entries = []
        # field id -> its ROW number (current filter) -- never the row OBJECT: this dialog is freed, so its
        # rows are C++-built and no Python wrapper of one is kept (widgets.add_row says why)
        self._rows = {}
        self._icons = {}                         # field id -> QIcon (decode each cache PNG once)
        self._disk_miss = set()                  # ids whose disk probe came back empty (skip re-stats)
        # The card the USER moved to (a click, the arrows) -- kept across refills. A refill's own highlight
        # (the first card) is never recorded: a later refill keeps only a card someone chose.
        self._chosen = None
        self._filling = False
        self._blank = QPixmap(CARD_W, CARD_H)
        self._blank.fill(Qt.GlobalColor.transparent)
        self._blank_icon = QIcon(self._blank)
        if self.thumbs is not None:              # receiver-scoped connects: Qt drops them with the dialog
            self.thumbs.ready.connect(self._thumb_ready)
            self.thumbs.missed.connect(self._thumb_missed)

        lay = QVBoxLayout(self)
        split = QSplitter()
        lay.addWidget(split, 1)

        # ---- left: the region list (the categories) ----
        self.regions = QListWidget()
        self.regions.setAccessibleName("Regions")
        widgets.add_row(self.regions, f"All regions  ·  {len(self._all)}")     # data None = every region
        for region, count in regions_of(self._all):
            widgets.add_row(self.regions, f"{region}  ·  {count}", data=region)
        self.regions.setCurrentRow(0)
        self.regions.currentRowChanged.connect(self._refill)
        split.addWidget(self.regions)

        # ---- right: search + the card grid ----
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(6, 0, 0, 0)
        self.q = QLineEdit(initial or "")
        self.q.setAccessibleName("Search fields")
        self.q.setPlaceholderText("Search by place, room, id, or FBG name — cargo, 1205, alxt_map016…")
        self.q.textChanged.connect(self._refill)
        # Enter and Down in the search box are the event filter's (eventFilter below): Enter picks the one
        # match or moves to the cards, Down moves to the cards
        self.q.installEventFilter(self)
        rv.addWidget(self.q)
        self.listw = QListWidget()
        self.listw.setAccessibleName("Field cards")
        self.listw.setViewMode(QListView.ViewMode.IconMode)
        self.listw.setResizeMode(QListView.ResizeMode.Adjust)
        self.listw.setMovement(QListView.Movement.Static)
        self.listw.setUniformItemSizes(True)
        self.listw.setIconSize(QSize(CARD_W, CARD_H))
        # every caption on one line, whatever its art's height (a wide room's art is shorter than the box)
        self.listw.setItemDelegate(ArtBoxDelegate(self.listw))
        # The cell is as tall as a card ASKS (_fit_grid), and re-asks whenever the grid's font or sheet
        # changes (eventFilter): the dial's new rung, and FIRST the dialog's own sheet, which lands while the
        # grid is laid into the dialog below -- so the filter goes on NOW, before that. It was CARD_H + 52px,
        # deaf to the text-size dial: at 150% the '#id' line under the room's name was clipped (measured
        # native: the card asked 195px of a 170px cell).
        self.listw.installEventFilter(self)
        self._fit_grid()
        self.listw.setSpacing(4)
        # ACTIVATED: the double-click AND Enter on a card (the list answers Enter itself)
        # (the view's activated(QModelIndex) and currentRowChanged: the ROW-NUMBER signals, never the
        # item-carrying ones, which hand Python a wrapper of each row they touch)
        self.listw.activated.connect(lambda _index: self._ok())
        self.listw.currentRowChanged.connect(self._describe)
        self.listw.currentRowChanged.connect(self._note_choice)
        rv.addWidget(self.listw, 1)
        self.info = QLabel("")
        self.info.setProperty("role", "muted")
        self.info.setWordWrap(True)
        rv.addWidget(self.info)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)

        bar = QHBoxLayout()
        use = QPushButton("Use this")
        use.setObjectName("accent")
        use.clicked.connect(self._ok)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        bar.addWidget(use)
        if self._place_members:
            self.place_btn = QPushButton("Place content on this field")
            self.place_btn.setEnabled(False)
            self.place_btn.setToolTip("Your open project already forks this room — open it on the "
                                      "Editor and click content onto its art.")
            self.place_btn.clicked.connect(self._place)
            bar.addWidget(self.place_btn)
        bar.addWidget(cancel)
        self.render_btn = None                   # previews off / no service -> there is nothing to render
        if thumbs_mod.enabled():
            bar.addSpacing(self.fontMetrics().averageCharWidth() * 3)
            cap = widgets.caption("Art renders in the background as you browse — the very first "
                                  "browse also builds the field index (~1–2 min).")
            # Stretched, so it takes the bar's free width and reads in two lines -- with a FLOOR of half
            # its own text, because Qt derives the shown dialog's minimum HEIGHT from the layout's
            # minimum WIDTH: an unfloored stretched caption is a sliver there (measured native: the
            # dialog's floor 526 -> 825px at 100%). Read from the caption's own font at build; the
            # dial cannot move while this modal is up.
            cap.setMinimumWidth(math.ceil(cap.fontMetrics().horizontalAdvance(cap.text()) / 2) + 8)
            bar.addWidget(cap, 3)
            if self.thumbs is not None:
                self.render_btn = widgets.SteadyButton(_RENDER_ALL, _RENDERING_WIDEST)
                self.render_btn.setProperty("role", "quiet")
                self.render_btn.setAccessibleName("Render all field art")
                self.render_btn.setToolTip(
                    "Render every field's art now, in the background, so the cards open with their "
                    "pictures. A field takes a few seconds, so an empty cache is tens of minutes of "
                    "work. Cards you scroll to still render first, and it keeps going if you close "
                    "this window.")
                self.render_btn.clicked.connect(self.on_render_all)
        bar.addStretch(1)
        if self.render_btn is not None:
            bar.addWidget(self.render_btn)
        lay.addLayout(bar)

        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.setInterval(_SCROLL_MS)
        self._scroll_timer.timeout.connect(self._request_visible)
        self.listw.verticalScrollBar().valueChanged.connect(lambda _v: self._scroll_timer.start())
        # a RESIZE reveals cards too (maximize the picker): without this they never asked for art
        self.listw.viewport().installEventFilter(self)
        # Enter in the region list moves to the cards (as in the search box), never past them to Use this: with
        # a card always highlighted, the default button would pick one nobody chose. (Installed once the search
        # box and the cards exist: the filter reads both.)
        self.regions.installEventFilter(self)

        self._refill()
        self._update_render_btn()
        widgets.fit_dialog(self, ch=170, list_rows=4, lines=0)
        self.q.setFocus()

    def done(self, r):
        """Close, then free the dialog (see the module doc: a parented popup otherwise outlives its use).
        Callers read ``result`` / ``place_member`` -- plain Python attributes -- so they still answer."""
        super().done(r)
        self.deleteLater()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and obj is self.listw.viewport():
            self._scroll_timer.start()
        # the TYPE first: the search box's filter is installed before the grid exists, and it hears the
        # box's own polish (a StyleChange) mid-construction
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange) and obj is getattr(self, "listw", None):
            self._fit_grid()
        if obj is self.q and event.type() == QEvent.Type.KeyPress and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._search_enter()
                return True                      # consumed: the dialog's default button must not run too
            if event.key() == Qt.Key.Key_Down and self.listw.count():
                self._to_cards()
                return True
        if obj is self.regions and event.type() == QEvent.Type.KeyPress and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier) and event.key() in (
                Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.listw.count():
                self._to_cards()
            return True                          # consumed: a region is not an answer
        return super().eventFilter(obj, event)

    def _card_ask(self) -> QSize:
        """What one card asks for, as the grid's own item delegate measures it: the art box, the caption's
        two lines (the room, then '#id') in the grid's font, and the sheet's row padding. Measured on a probe
        card whose art fills the box -- a real card's art is never taller -- so it answers before any card is
        listed and whatever the filter shows."""
        # the caption's shape: _refill_cards' "{room}\n#{id}"
        return widgets.probe_item_size(self.listw, "Room\n#32767", icon=self._blank_icon,
                                       alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

    def _fit_grid(self):
        """The card cell: the art's width plus its margins, and the height a card asks -- the art and both
        caption lines at the CURRENT text size. A cell shorter than the ask clips the card's bottom, which is
        the '#id' line."""
        grid = QSize(CARD_W + _CARD_MARGIN_W, self._card_ask().height())
        if grid != self.listw.gridSize():
            self.listw.setGridSize(grid)

    def _to_cards(self):
        """Move the keyboard into the card grid, on the highlighted card (the first after a refill)."""
        if self.listw.currentRow() < 0:
            self._filling = True                 # (the keyboard arriving is not a choice)
            try:
                self.listw.setCurrentRow(0)
            finally:
                self._filling = False
        self.listw.setFocus(Qt.FocusReason.TabFocusReason)

    def _note_choice(self, row):
        """A card the USER moved to (never a refill's highlight): the one a later refill keeps."""
        if not self._filling and row >= 0:
            self._chosen = widgets.row_data(self.listw, row)

    def _search_enter(self):
        """Enter in the search box: ONE match is the answer; SEVERAL move to the cards, on the first, so the
        arrows choose and Enter picks (it used to do nothing at all -- Enter only answered a lone match)."""
        if len(self._entries) == 1:
            self._ok()
        elif self._entries:
            self._to_cards()

    # ------------------------------------------------------------------ fill + filters
    def _region(self):
        return widgets.current_data(self.regions)

    def _refill(self, *_a):
        self._filling = True
        try:
            self._refill_cards()
        finally:
            self._filling = False

    def _refill_cards(self):
        region = self._region()
        q = (self.q.text() or "").strip().lower()
        self._entries = [e for e in self._all
                         if (region is None or e.region == region)
                         and (not q or q in e.name.lower() or q in e.summary.lower()
                              or q == str(e.id))]
        self.listw.clear()
        self._rows = {}
        for e in self._entries:
            self._rows[e.id] = widgets.add_row(
                self.listw, f"{e.room}\n#{e.id}", data=e.id, tooltip=f"{e.name}  ·  {e.summary}",
                align=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, icon=self._icon_for(e.id))
        if self._chosen in self._rows:
            self.listw.setCurrentRow(self._rows[self._chosen])     # the card the user chose survives a refill
        elif self._entries:
            self.listw.setCurrentRow(0)          # always a highlighted card: Use this / Enter / Down act on it
        where = f" in {region}" if region else ""
        off = "" if thumbs_mod.enabled() else "  ·  previews off"
        n = len(self._entries)
        text = f"{n} field{'' if n == 1 else 's'}{where}{off}"
        fid = widgets.current_data(self.listw)
        if fid is not None:
            # the count replaced _describe's line, so it names the highlighted card itself: that card is
            # what Use this and Enter answer with, whether or not anyone moved to it
            text += f"  ·  {next(e.name for e in self._entries if e.id == fid)} (#{fid})"
        if fid in self._place_members:           # ...and keeps why Place is lit
            text += f"  ·  already forked here as {self._place_members[fid]}"
        self.info.setText(text)
        self._scroll_timer.start()

    def _icon_for(self, fid) -> QIcon:
        ic = self._icons.get(fid)
        if ic is not None:
            return ic
        png = self.thumbs.cached(f"{_KEY}{fid}") if self.thumbs is not None else None
        if png is None and thumbs_mod.enabled() and fid not in self._disk_miss:
            # THE REOPEN HOLE: the field service's cached() is in-memory only, and its disk fast path
            # lives in request() -- whose synchronous answer emits NO ready(). A fresh session's dialog
            # therefore never painted art rendered last time (the user saw each browse "pick up further
            # down the list"). So the grid probes the WARM DISK CACHE itself, row-build time; a miss is
            # remembered so search-keystroke refills don't re-stat 800 files.
            disk = thumbs_mod.cached_thumb_fast(None, fid)
            if disk is not None:
                png = str(disk)
            else:
                self._disk_miss.add(fid)
        if png:
            ic = QIcon(png)                      # FILE-BACKED: decoded on first paint, not here
            self._icons[fid] = ic                # memo ONLY real art -- a blank must not mask a late render
            return ic
        return self._blank_icon

    def _request_visible(self):
        """Enqueue composites for the cards in (or one row shy of) the viewport -- never the list."""
        if self.thumbs is None or not thumbs_mod.enabled():
            return
        vp = self.listw.viewport().rect().adjusted(0, -CARD_H, 0, CARD_H)
        n = 0
        for fid, row in self._rows.items():
            if n >= _VISIBLE_BATCH:
                break
            r = self.listw.visualRect(self.listw.model().index(row, 0))
            if r.isValid() and r.intersects(vp):
                # already painted (memo'd from disk or a ready()) -> never spend the batch on it; a
                # warm request() answers synchronously WITHOUT ready(), so it would consume the cap
                # while painting nothing.
                if fid in self._icons:
                    continue
                png = self.thumbs.request(f"{_KEY}{fid}", None, fid)
                if png:                          # a warm synchronous answer paints NOW (no ready() comes)
                    self._icons[fid] = QIcon(png)
                    self.listw.item(row).setIcon(self._icons[fid])     # a temporary, released at once
                else:
                    n += 1
            elif r.isValid() and r.top() > vp.bottom():
                break                            # row order -- past the fold, done

    # ------------------------------------------------------------------ async arrivals
    def _thumb_ready(self, member, png):
        self._update_render_btn()                # any arrival may be a bulk one (cheap: a lock + a len)
        if not member.startswith(_KEY):          # the shared service also serves the Map/Inspector
            return
        try:
            fid = int(member[len(_KEY):])
        except ValueError:
            return
        row = self._rows.get(fid)
        if row is None:
            return
        # FILE-BACKED here too (the Models list keeps its arrivals eager, because a model preview can be
        # re-rendered over the same path): a real field's composite is written ONCE -- build_thumb hands
        # back an existing real_<id>.png untouched -- so no stale decode is possible, and a Render all
        # landing hundreds of fields into an open dialog decodes only the cards actually painted.
        ic = QIcon(png)
        self._icons[fid] = ic
        self.listw.item(row).setIcon(ic)            # a temporary, released at once

    def _thumb_missed(self, _member):
        """A build landed with no art (a field with nothing to composite): only the progress moves."""
        self._update_render_btn()

    # ------------------------------------------------------------------ render all
    def _update_render_btn(self):
        """The one button's two faces: 'Render all field art', or 'Stop rendering (N to go)' while the
        service's bulk lane has work waiting -- whichever dialog started it."""
        if self.render_btn is None:
            return
        left = self.thumbs.bulk_pending()
        self.render_btn.setText(f"Stop rendering ({left} to go)" if left else _RENDER_ALL)

    def all_jobs(self):
        """Every real field as a bulk-lane job, in field-id order (neighbouring rooms tend to share a
        game bundle, which the worker keeps loaded between builds)."""
        return [(f"{_KEY}{e.id}", None, e.id) for e in sorted(self._all, key=lambda e: e.id)]

    def on_render_all(self):
        """Toggle the background warm-up: queue every field without art behind the interactive
        requests, or stop it."""
        if self.thumbs is None or self.render_btn is None:
            return
        if self.thumbs.bulk_pending():
            n = self.thumbs.cancel_bulk()
            self.info.setText(f"Stopped — {n} field{'' if n == 1 else 's'} left unrendered. "
                              "What already rendered stays.")
        else:
            n = self.thumbs.request_many(self.all_jobs())
            self.info.setText(f"Rendering art for {n} field{'' if n == 1 else 's'} in the background."
                              if n else "Every field's art is already rendered.")
        self._update_render_btn()

    # ------------------------------------------------------------------ selection
    def _describe(self, row):
        fid = widgets.row_data(self.listw, row)
        if self.place_btn is not None:
            self.place_btn.setEnabled(fid in self._place_members)
        if fid is None:
            return
        e = next((x for x in self._entries if x.id == fid), None)
        if e is None:
            return
        note = f"{e.name}  ·  field #{e.id}  ·  {e.summary}"
        if e.id in self._place_members:
            note += f"  ·  already forked here as {self._place_members[e.id]}"
        self.info.setText(note)

    def _place(self):
        fid = widgets.current_data(self.listw)
        member = self._place_members.get(fid)
        if member is None:
            return
        self.place_member = member
        self.accept()

    def card(self, fid):
        """Field ``fid``'s card row as a TEMPORARY item (for a reader: its icon, its text), or None when
        the current filter hides it. Never keep it -- see ``_rows``."""
        row = self._rows.get(fid)
        return self.listw.item(row) if row is not None else None

    def _ok(self):
        fid = widgets.current_data(self.listw)
        if fid is None and len(self._entries) == 1:
            fid = widgets.row_data(self.listw, 0)
        if fid is None:
            return
        self.result = str(fid)
        self.accept()

"""The battle card pickers -- the Fork-a-battle dialog's two choices as picture cards, grouped by PLACE.

The siblings of :mod:`.fieldcards` and :mod:`.modelcards`, for the Battle tab's **Fork a battle…**: its
**Background (BBG)** row (``kind="bbg"``: every battle background, drawn looking into the arena with the
near walls cut away) and its **Fork scene** row (``kind="scene"``: every battle scene, its background with
the enemies it can field standing along the bottom). The text lists beside them (``Browse…``) name a
background ``BBG_B013`` and a scene ``EF_R007``; recognizing the one you mean is a VISUAL job.

The left list divides the cards by the place they are fought, read from the battle-location census
(:mod:`ff9mapkit.battle.locate` -- which real fields fight each scene). The census is cached on disk after
its first build (~10 s on the owner's machine); a picker opened before that lists the cards under their
name codes ("EF_…") and builds it on a worker thread, re-grouping when it lands. The catalog itself is the
baked Memoria table (:data:`ff9mapkit._scenedb.MAP_MODEL`), so the cards list with no install at all.

Art comes through the SHARED :class:`~.thumbs.BattleCardService` (one worker, one loaded p0data2 for both
pickers): warm disk cache answers instantly; cold cards render on the worker ONLY for the cards in view
(scroll-driven, debounced). **Render all** queues the rest on the bulk lane. Icons are FILE-BACKED -- a card
is written once under a versioned name, so no stale decode is possible. Closing the dialog DELETES it.

``result`` is the chosen name (``BBG_B013`` / ``EF_R007``), or None.
"""
from __future__ import annotations

import math
import threading

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget,
                               QPushButton, QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from ..battle import cardart
from . import thumbs as thumbs_mod, widgets
from .modelcards import ArtBoxDelegate

CARD_W, CARD_H = 168, 112                       # card art size (px; the 360x240 cache PNG scales down)
_CARD_MARGIN_W = 18                             # a card cell's width beyond its art (px, like the art)
_VISIBLE_BATCH = 40                             # max cold cards enqueued per scroll settle
_SCROLL_MS = 150
_RENDER_ALL = "Render all cards"
_RENDERING_WIDEST = "Stop rendering (888 to go)"   # 562 scenes, 177 backgrounds: three digits at most
_UNSET = object()

KINDS = {
    # kind -> (window title, accessible name of the grid, search placeholder, noun, plural)
    "bbg": ("Pick a battle background", "Battle background cards",
            "Search by background, place, scene, or monster — B013, evil forest, goblin…",
            "background", "backgrounds"),
    "scene": ("Pick a battle scene", "Battle scene cards",
              "Search by scene, place, monster, or background — EF_R007, ice cavern, fang…",
              "scene", "scenes"),
}


def _spawn_daemon(work):
    threading.Thread(target=work, name="ff9-battle-places", daemon=True).start()


class BattleCardPicker(QDialog):
    """A modal place-divided card grid over the battle backgrounds (``kind="bbg"``) or battle scenes
    (``kind="scene"``); ``result`` is the chosen name or None.

    ``battle_map`` is the location census to group by: left out, the picker takes the cached one, or builds it
    on a worker (``spawn``, a test seam) and re-groups when it lands; ``None`` means "no census" (name codes).
    ``extra`` adds names the baked table lacks (the install's own background list, when it was read)."""

    # the census read landed (a BattleMap, or the Exception) -- queued from the worker to the GUI thread
    _places_read = Signal(object)

    def __init__(self, parent, palette, cards, *, kind="bbg", initial="", extra=(), battle_map=_UNSET,
                 spawn=None):
        super().__init__(parent)
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {sorted(KINDS)}, not {kind!r}")
        title, grid_name, placeholder, self._noun, self._plural = KINDS[kind]
        self.setWindowTitle(title)
        self.kind = kind
        self.pal = palette
        self.thumbs = cards
        self.result = None
        self._extra = tuple(extra or ())
        self._entries = []
        self._rows = {}                          # name -> its ROW number (never the row object: see fieldcards)
        self._icons = {}                         # name -> QIcon (file-backed, real art only)
        self._chosen = None                      # the card the USER moved to (kept across refills)
        self._filling = False
        self._places_note = ""
        self._blank = QPixmap(CARD_W, CARD_H)
        self._blank.fill(Qt.GlobalColor.transparent)
        self._blank_icon = QIcon(self._blank)
        if battle_map is _UNSET:
            from ..battle import locate
            self._bm = locate.cached_map()
            want_build = self._bm is None and thumbs_mod.enabled()
        else:
            self._bm = battle_map
            want_build = False
        self._all = self._catalog()
        if self.thumbs is not None:              # receiver-scoped connects: Qt drops them with the dialog
            self.thumbs.ready.connect(self._thumb_ready)
            self.thumbs.missed.connect(self._thumb_missed)
        self._places_read.connect(self._on_places_read)

        lay = QVBoxLayout(self)
        split = QSplitter()
        lay.addWidget(split, 1)

        # ---- left: the place list (the categories) ----
        self.regions = QListWidget()
        self.regions.setAccessibleName("Places")
        self.regions.currentRowChanged.connect(self._refill)
        split.addWidget(self.regions)

        # ---- right: search + the card grid ----
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(6, 0, 0, 0)
        # An EXACT name (what a filled box hands in: the Fork row, a form's Browse…) opens ON that card, in its
        # place, highlighted among its neighbours; anything else is a search. Filtering to the one card the box
        # already names showed nothing to compare it with.
        exact = (initial or "").strip().upper()
        self._open_on = exact if any(e.name == exact for e in self._all) else None
        self.q = QLineEdit("" if self._open_on else (initial or ""))
        self.q.setAccessibleName(f"Search {self._plural}")
        self.q.setPlaceholderText(placeholder)
        self.q.textChanged.connect(self._refill)
        self.q.installEventFilter(self)          # Enter / Down move to the cards (eventFilter)
        rv.addWidget(self.q)
        self.listw = QListWidget()
        self.listw.setAccessibleName(grid_name)
        self.listw.setViewMode(QListView.ViewMode.IconMode)
        self.listw.setResizeMode(QListView.ResizeMode.Adjust)
        self.listw.setMovement(QListView.Movement.Static)
        self.listw.setUniformItemSizes(True)
        self.listw.setIconSize(QSize(CARD_W, CARD_H))
        self.listw.setItemDelegate(ArtBoxDelegate(self.listw))   # every caption on one baseline
        # the cell re-asks its height when the grid's font or sheet changes (the text-size dial): installed
        # BEFORE the grid is laid into the dialog, whose sheet lands then
        self.listw.installEventFilter(self)
        self._fit_grid()
        self.listw.setSpacing(4)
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
        bar.addWidget(cancel)
        self.render_btn = None                   # previews off / no service -> there is nothing to render
        if thumbs_mod.enabled():
            bar.addSpacing(self.fontMetrics().averageCharWidth() * 3)
            cap = widgets.caption("Cards render from your FF9 install as you browse — under a second each.")
            # stretched, with a floor of half its text: an unfloored stretched caption is a sliver, and Qt
            # derives the dialog's minimum HEIGHT from that minimum width (fieldcards measured it)
            cap.setMinimumWidth(math.ceil(cap.fontMetrics().horizontalAdvance(cap.text()) / 2) + 8)
            bar.addWidget(cap, 3)
            if self.thumbs is not None:
                self.render_btn = widgets.SteadyButton(_RENDER_ALL, _RENDERING_WIDEST)
                self.render_btn.setProperty("role", "quiet")
                self.render_btn.setAccessibleName("Render all cards")
                self.render_btn.setToolTip(
                    f"Render every {self._noun}'s card now, in the background, so the cards open with "
                    "their pictures. Cards you scroll to still render first, and it keeps going if you "
                    "close this window.")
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
        self.listw.viewport().installEventFilter(self)    # a RESIZE reveals cards too
        self.regions.installEventFilter(self)

        self._fill_regions()
        if self._open_on:
            self._show_card(self._open_on)
        self._update_render_btn()
        widgets.fit_dialog(self, ch=170, list_rows=4, lines=0)
        self.q.setFocus()
        if want_build:
            self._places_note = "Finding where each battle is fought (first time only)…"
            self._refill()
            (spawn or _spawn_daemon)(self._read_places)

    def _show_card(self, name):
        """Open on ``name``: its first place selected, the card highlighted (and kept across refills), in view."""
        e = next((x for x in self._all if x.name == name), None)
        if e is None:
            return
        self._chosen = name
        for i in range(self.regions.count()):
            if widgets.row_data(self.regions, i) == e.places[0]:
                self.regions.setCurrentRow(i)          # refills; the chosen card is re-highlighted
                break
        row = self._rows.get(name)
        if row is not None:
            self.listw.setCurrentRow(row)
            self.listw.scrollToItem(self.listw.item(row))

    def done(self, r):
        """Close, then free the dialog (a parented popup otherwise outlives its use). ``result`` still answers."""
        super().done(r)
        self.deleteLater()

    # ------------------------------------------------------------------ the catalog + its places
    def _catalog(self):
        if self.kind == "bbg":
            return cardart.bbg_entries(self._bm, self._extra)
        return cardart.scene_entries(self._bm)

    def _read_places(self):
        """WORKER: build the location census (single-flight in ``locate``) and hand it to the GUI thread."""
        from ..battle import locate
        try:
            res = locate.build_map()
        except Exception as e:                   # noqa: BLE001 -- no install / no UnityPy / a read error
            res = e
        try:
            self._places_read.emit(res)
        except RuntimeError:
            pass                                 # the dialog was closed and freed mid-build: nobody to tell

    def _on_places_read(self, res):
        """GUI thread: the census landed -- re-group (keeping the place and the card the user chose)."""
        if isinstance(res, Exception):
            self._places_note = "Places unavailable — listed by name code."
            self._refill()
            return
        self._bm = res
        self._places_note = ""
        self._all = self._catalog()
        self._fill_regions()

    def _fill_regions(self):
        keep = widgets.current_data(self.regions)
        self.regions.blockSignals(True)
        try:
            self.regions.clear()
            widgets.add_row(self.regions, f"Everywhere  ·  {len(self._all)}")     # data None = every group
            row = 0
            for i, (group, count) in enumerate(cardart.groups_of(self._all, self._bm), start=1):
                widgets.add_row(self.regions, f"{group}  ·  {count}", data=group)
                if group == keep:
                    row = i
            self.regions.setCurrentRow(row)
        finally:
            self.regions.blockSignals(False)
        self._refill()

    # ------------------------------------------------------------------ the grid's size
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and hasattr(self, "listw") and obj is self.listw.viewport():
            self._scroll_timer.start()
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange) and obj is getattr(self, "listw", None):
            self._fit_grid()
        if obj is getattr(self, "q", None) and event.type() == QEvent.Type.KeyPress and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._search_enter()
                return True                      # consumed: the default button must not run too
            if event.key() == Qt.Key.Key_Down and self.listw.count():
                self._to_cards()
                return True
        if obj is getattr(self, "regions", None) and event.type() == QEvent.Type.KeyPress and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier) and event.key() in (
                Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.listw.count():
                self._to_cards()
            return True                          # consumed: a place is not an answer
        return super().eventFilter(obj, event)

    def _card_ask(self) -> QSize:
        """What one card asks for, as the grid's delegate measures it: the art box and both caption lines (the
        name, then the place / monsters) in the grid's font -- answered before any card is listed."""
        return widgets.probe_item_size(self.listw, "BBG_B0000\nPlace", icon=self._blank_icon,
                                       alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

    def _fit_grid(self):
        """The card cell: the art's width plus its margins, and the height a card asks at the CURRENT text size
        (a cell shorter than the ask clips the second caption line)."""
        grid = QSize(CARD_W + _CARD_MARGIN_W, self._card_ask().height())
        if grid != self.listw.gridSize():
            self.listw.setGridSize(grid)

    # ------------------------------------------------------------------ keyboard
    def _to_cards(self):
        if self.listw.currentRow() < 0:
            self._filling = True                 # (the keyboard arriving is not a choice)
            try:
                self.listw.setCurrentRow(0)
            finally:
                self._filling = False
        self.listw.setFocus(Qt.FocusReason.TabFocusReason)

    def _note_choice(self, row):
        if not self._filling and row >= 0:
            self._chosen = widgets.row_data(self.listw, row)

    def _search_enter(self):
        if len(self._entries) == 1:
            self._ok()
        elif self._entries:
            self._to_cards()

    # ------------------------------------------------------------------ fill + filter
    def _member(self, name) -> str:
        return f"{self.kind}:{name}"

    def _refill(self, *_a):
        self._filling = True
        try:
            self._refill_cards()
        finally:
            self._filling = False

    def _refill_cards(self):
        group = widgets.current_data(self.regions)
        q = (self.q.text() or "").strip().lower()
        self._entries = [e for e in self._all
                         if (group is None or group in e.places) and (not q or q in e.search)]
        self.listw.clear()
        self._rows = {}
        for e in self._entries:
            text = f"{e.name}\n{e.caption}" if e.caption else e.name
            self._rows[e.name] = widgets.add_row(
                self.listw, text, data=e.name, tooltip=e.summary,
                align=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, icon=self._icon_for(e.name))
        if self._chosen in self._rows:
            self.listw.setCurrentRow(self._rows[self._chosen])   # the card the user chose survives a refill
        elif self._entries:
            self.listw.setCurrentRow(0)          # always a highlighted card: Use this / Enter / Down act on it
        n = len(self._entries)
        bits = [f"{n} {self._noun if n == 1 else self._plural}" + (f" in {group}" if group else "")]
        if not thumbs_mod.enabled():
            bits.append("previews off")
        if self._places_note:
            bits.append(self._places_note)
        name = widgets.current_data(self.listw)
        if name is not None:
            bits.append(next(e.summary for e in self._entries if e.name == name))
        self.info.setText("  ·  ".join(bits))
        self._scroll_timer.start()

    def _icon_for(self, name) -> QIcon:
        ic = self._icons.get(name)
        if ic is not None:
            return ic
        png = self.thumbs.cached(self._member(name)) if self.thumbs is not None else None
        if png:
            ic = QIcon(png)                      # FILE-BACKED: decoded on first paint, not here
            self._icons[name] = ic               # memo ONLY real art -- a blank must not mask a late render
            return ic
        return self._blank_icon

    def _request_visible(self):
        """Enqueue renders for the cards in (or one row shy of) the viewport -- never the whole list."""
        if self.thumbs is None or not thumbs_mod.enabled():
            return
        vp = self.listw.viewport().rect().adjusted(0, -CARD_H, 0, CARD_H)
        n = 0
        for name, row in self._rows.items():
            if n >= _VISIBLE_BATCH:
                break
            r = self.listw.visualRect(self.listw.model().index(row, 0))
            if r.isValid() and r.intersects(vp):
                if name in self._icons:
                    continue
                png = self.thumbs.request(self._member(name))
                if png:                          # a warm answer paints NOW (no ready() comes for it)
                    self._icons[name] = QIcon(png)
                    self.listw.item(row).setIcon(self._icons[name])     # a temporary, released at once
                else:
                    n += 1
            elif r.isValid() and r.top() > vp.bottom():
                break                            # row order -- past the fold, done

    # ------------------------------------------------------------------ async arrivals
    def _thumb_ready(self, member, png):
        self._update_render_btn()
        kind, _sep, name = member.partition(":")
        if kind != self.kind:                    # the shared service serves both pickers
            return
        row = self._rows.get(name)
        if row is None:
            return
        ic = QIcon(png)                          # file-backed: a card is written once, under a versioned name
        self._icons[name] = ic
        self.listw.item(row).setIcon(ic)            # a temporary, released at once

    def _thumb_missed(self, _member):
        self._update_render_btn()

    # ------------------------------------------------------------------ render all
    def _update_render_btn(self):
        if self.render_btn is None:
            return
        left = self.thumbs.bulk_pending()
        self.render_btn.setText(f"Stop rendering ({left} to go)" if left else _RENDER_ALL)

    def all_jobs(self):
        """Every card of this kind as a bulk-lane member, in catalog order."""
        return [self._member(e.name) for e in self._all]

    def on_render_all(self):
        """Toggle the background warm-up: queue every card without art behind the interactive requests, or stop."""
        if self.thumbs is None or self.render_btn is None:
            return
        if self.thumbs.bulk_pending():
            n = self.thumbs.cancel_bulk()
            self.info.setText(f"Stopped — {n} card{'' if n == 1 else 's'} left unrendered. "
                              "What already rendered stays.")
        else:
            n = self.thumbs.request_many(self.all_jobs())
            self.info.setText(f"Rendering {n} card{'' if n == 1 else 's'} in the background."
                              if n else f"Every {self._noun}'s card is already rendered.")
        self._update_render_btn()

    # ------------------------------------------------------------------ selection
    def _describe(self, row):
        name = widgets.row_data(self.listw, row)
        if name is None:
            return
        e = next((x for x in self._entries if x.name == name), None)
        if e is not None:
            self.info.setText(e.summary)

    def card(self, name):
        """``name``'s card row as a TEMPORARY item (for a reader), or None when the filter hides it."""
        row = self._rows.get(name)
        return self.listw.item(row) if row is not None else None

    def _ok(self):
        name = widgets.current_data(self.listw)
        if name is None and len(self._entries) == 1:
            name = widgets.row_data(self.listw, 0)
        if name is None:
            return
        self.result = name
        self.accept()


# ================================================================== a box's fight, shown under its form ===
class _FitArt(QLabel):
    """A card picture that FITS ITS COLUMN: 3:2, as wide as it is given up to ``widest`` px, never a floor
    wider than a narrow column -- the Editor page's form column is a third of the window, and a fixed-width
    card put a horizontal scrollbar under the whole form."""

    def __init__(self, widest, narrowest):
        super().__init__()
        self._widest, self._narrowest = widest, narrowest
        self._src = QPixmap()
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMaximumWidth(widest)

    def set_art(self, pix):
        self._src = pix if pix is not None else QPixmap()
        self.setText("")
        self._rescale()

    def clear_art(self, text=""):
        self._src = QPixmap()
        self.setPixmap(QPixmap())
        self.setText(text)

    def has_art(self) -> bool:
        return not self._src.isNull()

    def sizeHint(self):                      # noqa: N802 (Qt override)
        return QSize(self._widest, self._widest * 2 // 3)

    def minimumSizeHint(self):               # noqa: N802 (Qt override)
        return QSize(self._narrowest, self._narrowest * 2 // 3)

    def hasHeightForWidth(self):             # noqa: N802 (Qt override)
        return True

    def heightForWidth(self, w):             # noqa: N802 (Qt override)
        return min(w, self._widest) * 2 // 3

    def resizeEvent(self, ev):               # noqa: N802 (Qt override)
        super().resizeEvent(ev)
        self._rescale()

    def _rescale(self):
        if self._src.isNull():
            return
        w = max(1, min(self.width(), self._widest))
        self.setPixmap(self._src.scaled(w, w * 2 // 3, Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation))


class SceneCardPreview(QWidget):
    """The card of the fight a form box names -- the field ``[encounter]``'s Battle scene -- under the form,
    following the box as it is typed or picked. :meth:`show_value` takes the box's text (an id or a name);
    the art comes through the shared :class:`~.thumbs.BattleCardService` (cache now, else when it lands).
    The caption says who it fields and where (the census, when cached -- never built from here). The card
    sits ABOVE its caption and scales to the column (:class:`_FitArt`)."""

    def __init__(self, palette, cards, parent=None, *, battle_map=_UNSET):
        super().__init__(parent)
        self.pal, self.cards = palette, cards
        self._bm = battle_map                          # _UNSET: read the cached census on first need
        self._member = None
        ch = self.fontMetrics().averageCharWidth()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(ch)
        self.art = _FitArt(ch * 52, ch * 16)
        self.art.setProperty("role", "muted")
        self.art.setWordWrap(True)
        self.art.setAccessibleName("Battle scene card")
        self.caption = widgets.caption("")
        self.caption.setWordWrap(True)
        lay.addWidget(self.art)
        lay.addWidget(self.caption)
        if cards is not None:
            cards.ready.connect(self._ready)
            cards.missed.connect(self._missed)

    def _census(self):
        if self._bm is _UNSET:
            from ..battle import locate
            try:
                self._bm = locate.cached_map()
            except Exception:                            # noqa: BLE001 -- no install: names stay codes
                self._bm = None
        return self._bm

    def show_value(self, text):
        text = (text or "").strip()
        name = cardart.scene_of(text)
        self._member = None
        self.art.clear_art()
        self.art.setVisible(name is not None)          # no scene: the caption alone, no empty card-sized hole
        if not text:
            self.caption.setText("No battle scene: this field has no random battles.")
            return
        if name is None:
            self.caption.setText(f"“{text}” is not a battle scene in the game's table. Browse… lists them.")
            return
        self.caption.setText(cardart.scene_summary(self._census(), name))
        if self.cards is None:
            self.art.clear_art("No preview")
            return
        self._member = f"scene:{name}"
        png = self.cards.request(self._member)
        if png:
            self._paint(png)
        else:
            self.art.clear_art("Drawing the card…")

    def _paint(self, png):
        pix = QPixmap(png)
        if pix.isNull():
            self.art.clear_art("No preview")
            return
        self.art.set_art(pix)

    def _ready(self, member, png):
        if member == self._member:
            self._paint(png)

    def _missed(self, member):
        if member == self._member:
            self.art.clear_art("No preview")


# ======================================================= a donor scene's enemies, picked by picture ===
class EnemyTypePicker(QDialog):
    """Pick one enemy TYPE of a battle scene by picture -- a re-skin's ``model_type`` (which of the donor
    scene's enemies to look like). The scene's types are read off the GUI thread (``read(scene)`` ->
    :func:`ff9mapkit.battle.cardart.scene_types` rows; it loads the install once), each shown with its
    model's preview. ``result`` is the chosen type number, or None."""
    _types_read = Signal(object)

    def __init__(self, parent, palette, cards, scene, read, *, initial=None, spawn=None):
        super().__init__(parent)
        self.pal, self.cards, self.scene = palette, cards, scene
        self.result = None
        self._initial = initial
        self._rows = []
        self._geo_items = {}                           # "geo:<name>" -> [QListWidgetItem]
        self.setWindowTitle(f"Pick an enemy from {scene}")
        fm = self.fontMetrics()
        self._side = fm.averageCharWidth() * 16
        lay = QVBoxLayout(self)
        self.note = widgets.caption(f"Reading {scene}'s enemies…")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setIconSize(QSize(self._side, self._side))
        self.grid.setGridSize(QSize(self._side + fm.averageCharWidth() * 4, self._side + fm.height() * 3))
        self.grid.setWordWrap(True)
        self.grid.setAccessibleName(f"{scene} enemy types")
        self.grid.itemDoubleClicked.connect(lambda _i: self._ok())
        self.grid.currentRowChanged.connect(lambda _r: self.use_btn.setEnabled(self.grid.currentRow() >= 0))
        lay.addWidget(self.grid, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.use_btn = QPushButton("Use this enemy")
        self.use_btn.setEnabled(False)
        self.use_btn.setDefault(True)
        self.use_btn.clicked.connect(self._ok)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row.addWidget(self.use_btn)
        row.addWidget(cancel)
        lay.addLayout(row)
        if cards is not None:
            cards.ready.connect(self._ready)
        self._types_read.connect(self._fill)
        widgets.fit_dialog(self, ch=72, lines=16)

        def work(scene=scene):
            try:
                res = read(scene)
            except Exception as e:                       # noqa: BLE001 -- no install / not in it: say so
                res = e
            try:
                self._types_read.emit(res)
            except RuntimeError:                         # the dialog was closed and freed first
                pass
        (spawn or _spawn_daemon)(work)

    def _fill(self, res):
        from PySide6.QtWidgets import QListWidgetItem
        if isinstance(res, Exception):
            self.note.setText(f"Couldn't read {self.scene}'s enemies — {res}")
            widgets.set_state(self.note, "warn")
            return
        self._rows = list(res)
        self.note.setText(f"{self.scene} carries {len(self._rows)} enemy type"
                          f"{'' if len(self._rows) == 1 else 's'}. The re-skinned slot takes the one you pick's "
                          "body and animations; its own attacks and stats stay.")
        for t, geo, name in self._rows:
            item = QListWidgetItem(f"{name or geo or 'unknown'}\ntype {t}")
            item.setData(Qt.ItemDataRole.UserRole, t)
            item.setToolTip(f"type {t} · {geo or 'no model'}")
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.grid.addItem(item)
            if geo and self.cards is not None:
                member = f"geo:{geo}"
                self._geo_items.setdefault(member, []).append(item)
                png = self.cards.request(member)
                if png:
                    item.setIcon(QIcon(QPixmap(png)))
            if t == self._initial:
                self.grid.setCurrentItem(item)

    def _ready(self, member, png):
        for item in self._geo_items.get(member, []):
            item.setIcon(QIcon(QPixmap(png)))

    def _ok(self):
        item = self.grid.currentItem()
        if item is None:
            return
        self.result = int(item.data(Qt.ItemDataRole.UserRole))
        self.accept()

    def done(self, r):
        super().done(r)
        self.deleteLater()

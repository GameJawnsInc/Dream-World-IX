"""The card-grid model picker -- a big visual browse over the GEO catalog.

The Models tab's list (and the catalog picker's text rows) identify a model by NAME; finding "the
one you want" among ~2000 rows is really a VISUAL search, so this dialog shows the same catalog as a
grid of thumbnail CARDS: search + group / field-only / no-geometry filters on top, the art large
enough to recognize, double-click (or Use this) returns the GEO name.

Preview discipline: thumbnails come through the SHARED :class:`~.thumbs.ModelThumbService` -- warm
disk cache answers instantly (one stat), cold renders are requested ONLY for the cards actually in
view (scroll-driven, debounced), so opening the dialog never floods the render queue with 2000 jobs.
A machine without the install degrades to labeled cards with no art.

**Render all previews** (the Models tab's Previews menu verb, here too) queues every un-rendered model
on the service's BULK lane, behind any card scrolled into view; it keeps going after the dialog
closes, and the button reads "Stop rendering (N to go)" while it runs.

Icons are FILE-BACKED (``QIcon(path)``) at row build -- Qt decodes a PNG on its card's first paint,
so a warm cache costs the open a stat per model, not a GUI-thread decode each. Closing the dialog
DELETES it: every call site parents it to a long-lived widget, and each popup used to live on for
the session, holding its decoded art and answering every render that landed.

The no-geometry filter reads the render worker's ``absent`` sidecars (models PROBED and found
unshipped -- PSX-era catalog leftovers with nothing to place, preview, or reskin). It is honest
about its source: a fresh cache hides nothing, and the set grows live as renders land
(:attr:`~.thumbs.ModelThumbService.missed`).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QFontMetricsF, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListView, QPushButton, QStyledItemDelegate,
                               QStyleOptionViewItem, QVBoxLayout)

from .. import catalog
from ..models import thumbcache
from . import thumbs as thumbs_mod, widgets

CARD_ICON = 112                                  # card art size (px; the 256px cache PNG scales down)
_CARD_MARGIN_W = 44                              # a card cell's width beyond its art (px, like the art)
_VISIBLE_BATCH = 80                              # max cold renders enqueued per scroll settle
_SCROLL_MS = 150                                 # scroll-settle debounce before requesting renders
_RENDER_ALL = "Render all previews"              # the Models tab's Previews-menu verb, same words
_RENDERING_WIDEST = "Stop rendering (888 to go)"   # ~700 models: three digits at most

# combo label -> catalog.models(group=...) arg (None = all). Shared with the Models tab (one list,
# one order -- the tab's smoke indexes into it by position).
GROUPS = [
    ("All groups", None),
    ("Characters (MAIN)", "MAIN"),
    ("NPCs", "NPC"),
    ("Monsters", "MON"),
    ("Sub && world (SUB)", "SUB"),
    ("Weapons (WEP)", "WEP"),
    ("Accessories (ACC)", "ACC"),
]


def absent_geo_ids() -> set:
    """The probed no-geometry id set (one sidecar scan; empty on a fresh cache)."""
    return thumbcache.absent_ids()


def filter_models(query, group, *, field_only=False, hide_absent=False, absent=frozenset()):
    """The shared browse filter: ``(entries, hidden_count)``. ``hide_absent`` drops the ids in
    ``absent`` (the probed no-geometry set) and reports how many it dropped -- the count label says
    so, so rows never vanish silently."""
    entries = catalog.models(query or None, group=group, field_only=field_only)
    if hide_absent and absent:
        kept = [m for m in entries if m.id not in absent]
        return kept, len(entries) - len(kept)
    return entries, 0


def unrendered_names(thumbs, absent) -> list:
    """Every catalog model with no preview yet and not probed as no-geometry -- what Render all queues
    (shared by this dialog and the Models tab's Previews menu, so the two never disagree)."""
    return [m.name for m in catalog.all_models()
            if m.id not in absent and thumbs.cached(m.name) is None]


def _card_label(m) -> str:
    """Two card lines: the GEO name minus its constant prefix (fits the grid cell), then the id."""
    short = m.name[4:] if m.name.startswith("GEO_") else m.name
    return f"{short}\nid {m.id}"


class ArtBoxDelegate(QStyledItemDelegate):
    """Every card lays its art out in the WHOLE art box (the view's icon size), so every caption starts
    on one line -- this picker's and the field card picker's.

    Qt's delegate shrinks a card's decoration to its art's own aspect fit and starts the caption right
    under it. So a card whose art is shorter than the box (a wide field, a squat model) drew its caption
    higher than a card with no art yet, whose blank placeholder fills the box: captions on two baselines
    in one row (GUI audit, batch 9). Here the decoration is the box whatever the art measures -- QIcon
    paints the art centred in it -- and a card with no icon at all reserves the box too.

    ``cell`` (None: every card asks its own size) is the size EVERY card asks when a picker sets it: the model
    picker's, fitted to the widest caption the grid must show whole (:meth:`ModelCardPicker._fit_grid`). The
    grid lists its cards at one uniform size -- Qt takes it from one card -- so a card whose name was wider than
    that card's was cut short ('ACC_F0_B…' at 150%) whatever the cell gave it."""

    cell = None

    def sizeHint(self, option, index):             # noqa: N802 (Qt override)
        return QSize(self.cell) if self.cell is not None else super().sizeHint(option, index)

    def initStyleOption(self, option, index):      # noqa: N802 (Qt override)
        box = QSize(option.decorationSize)         # the view's icon size, before the art's fit shrinks it
        super().initStyleOption(option, index)
        option.features |= QStyleOptionViewItem.ViewItemFeature.HasDecoration
        option.decorationSize = box


class ModelCardPicker(QDialog):
    """A modal card grid over ``catalog.models``; ``result`` is the chosen GEO name (or None)."""

    def __init__(self, parent, palette, model_thumbs, *, initial="", group_index=0,
                 field_only=False, hide_no_geometry=True):
        super().__init__(parent)
        self.setWindowTitle("Pick a model")
        self.pal = palette
        self.thumbs = model_thumbs
        self.result = None
        self._entries = []
        # geo name -> its ROW number (current filter) -- never the row OBJECT: this dialog is freed, so its
        # rows are C++-built and no Python wrapper of one is kept (widgets.add_row says why)
        self._rows = {}
        self._icons = {}                         # geo name -> QIcon (decode each cache PNG once)
        # gated like every other cache read: a NO_THUMBS run never scans the real preview cache
        self._absent = absent_geo_ids() if thumbs_mod.enabled() else set()
        self._blank = QPixmap(CARD_ICON, CARD_ICON)   # constant-size placeholder: cards never reflow
        self._blank.fill(Qt.GlobalColor.transparent)
        self._blank_icon = QIcon(self._blank)
        # every caption's first line the grid can list: the cell is fitted to the widest at the live font
        self._captions = sorted({_card_label(m).split("\n", 1)[0] for m in catalog.all_models()})
        if self.thumbs is not None:              # receiver-scoped connects: Qt drops them with the dialog
            self.thumbs.ready.connect(self._thumb_ready)
            self.thumbs.missed.connect(self._thumb_missed)

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.q = QLineEdit(initial or "")
        self.q.setAccessibleName("Search models")
        self.q.setPlaceholderText("Search by name, token, or a friendly name — vivi, GRN, MON_B3…")
        self.q.textChanged.connect(self._refill)
        self.q.returnPressed.connect(self._ok)
        top.addWidget(self.q, 1)
        self.group = QComboBox()
        self.group.setAccessibleName("Filter models by group")
        for label, _arg in GROUPS:
            self.group.addItem(label)
        self.group.setCurrentIndex(group_index)
        self.group.currentIndexChanged.connect(self._refill)
        top.addWidget(self.group)
        lay.addLayout(top)
        frow = QHBoxLayout()
        self.field_only = QCheckBox("Field-placeable only")
        self.field_only.setToolTip("Keep the field-form (F*) models — the ones an [[npc]] can wear.")
        self.field_only.setChecked(bool(field_only))
        self.field_only.toggled.connect(self._refill)
        frow.addWidget(self.field_only)
        self.no_geo = QCheckBox("Hide models with no geometry")
        self.no_geo.setToolTip("Drop the ids probed as UNSHIPPED (PSX-era catalog leftovers with "
                               "nothing to place or preview). The set fills in as previews render — "
                               "a fresh cache hides nothing yet.")
        self.no_geo.setChecked(bool(hide_no_geometry))
        self.no_geo.toggled.connect(self._refill)
        frow.addWidget(self.no_geo)
        frow.addStretch(1)
        self.render_btn = None                   # previews off / no service -> there is nothing to render
        if thumbs_mod.enabled() and self.thumbs is not None:
            self.render_btn = widgets.SteadyButton(_RENDER_ALL, _RENDERING_WIDEST)
            self.render_btn.setProperty("role", "quiet")
            self.render_btn.setAccessibleName("Render all previews")
            self.render_btn.setToolTip("Render every model's preview now, in the background — a "
                                       "fraction of a second each, a few minutes for the whole "
                                       "catalog. Cards you scroll to still render first, and it "
                                       "keeps going if you close this window.")
            self.render_btn.clicked.connect(self.on_render_all)
            frow.addWidget(self.render_btn)
        lay.addLayout(frow)

        self.listw = QListWidget()
        self.listw.setAccessibleName("Model cards")
        self.listw.setViewMode(QListView.ViewMode.IconMode)
        self.listw.setResizeMode(QListView.ResizeMode.Adjust)
        self.listw.setMovement(QListView.Movement.Static)
        self.listw.setUniformItemSizes(True)
        self.listw.setIconSize(QSize(CARD_ICON, CARD_ICON))
        self._cards = ArtBoxDelegate(self.listw)   # one caption line, whatever the art's height; one card size
        self.listw.setItemDelegate(self._cards)
        # The cell is as tall as a card ASKS (_fit_grid), re-asked whenever the grid's font or sheet changes
        # (eventFilter): the dial's new rung, and FIRST the dialog's own sheet, which lands while the grid is
        # laid into the dialog below -- so the filter goes on NOW, before that. It was CARD_ICON + 54px, deaf
        # to the text-size dial: at 150% a card with no art yet had its 'id NNN' line cut (native snap).
        self.listw.installEventFilter(self)
        self._fit_grid()
        self.listw.setSpacing(4)
        # the view's doubleClicked(QModelIndex) and currentRowChanged: the ROW-NUMBER signals, never the
        # item-carrying ones, which hand Python a wrapper of each row they touch
        self.listw.doubleClicked.connect(lambda _index: self._ok())
        self.listw.currentRowChanged.connect(self._describe)
        lay.addWidget(self.listw, 1)

        self.info = QLabel("")
        self.info.setProperty("role", "muted")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        bar = QHBoxLayout()
        use = QPushButton("Use this")
        use.setObjectName("accent")
        use.clicked.connect(self._ok)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        bar.addWidget(use)
        bar.addWidget(cancel)
        bar.addStretch(1)
        lay.addLayout(bar)

        # scroll-driven renders: request only what the viewport shows, after the scroll settles
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.setInterval(_SCROLL_MS)
        self._scroll_timer.timeout.connect(self._request_visible)
        self.listw.verticalScrollBar().valueChanged.connect(lambda _v: self._scroll_timer.start())

        self._refill()
        self._update_render_btn()
        widgets.fit_dialog(self, ch=150, list_rows=4, lines=0)
        self.q.setFocus()

    def done(self, r):
        """Close, then free the dialog (see the module doc: a parented popup otherwise outlives its use).
        Callers read ``result`` -- a plain Python attribute -- so it still answers."""
        super().done(r)
        self.deleteLater()

    def eventFilter(self, obj, event):
        if obj is self.listw and event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit_grid()
        return super().eventFilter(obj, event)

    def _widest_caption(self) -> str:
        """The catalog's widest card name in the grid's font NOW (the text dial moves it)."""
        fm = QFontMetricsF(self.listw.font())
        return max(self._captions, key=fm.horizontalAdvance, default="Model")

    def _card_ask(self) -> QSize:
        """What one card asks for, as the grid's own item delegate measures it (``widgets.probe_item_size``):
        the art box, the caption's two lines (the WIDEST name the catalog holds, then 'id NNN') in the grid's
        font, and the sheet's row padding. A probe card whose art fills the box -- a real card's art is never
        taller -- so it answers before any card is listed and whatever the filters show. Measured with the
        delegate's own ``cell`` off: it asks what a card NEEDS, not what it was last told."""
        # the caption's shape: _card_label's "{short}\nid {id}"
        dg = self._cards
        held, dg.cell = dg.cell, None
        try:
            return widgets.probe_item_size(self.listw, f"{self._widest_caption()}\nid 9999", icon=self._blank_icon,
                                           alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        finally:
            dg.cell = held

    def _fit_grid(self):
        """The card: what the widest card asks -- the art and both caption lines at the CURRENT text size -- and
        every card asks that (``ArtBoxDelegate.cell``). The cell: that card and a gutter of one em of the grid's
        font, never narrower than the art's width plus its margins. A cell shorter than the ask clips the card's
        bottom, which is the 'id NNN' line; a card narrower than its name cuts the name short -- the cell was the
        art's width plus a px constant, deaf to the dial, and at 150% 'ACC_F0_BMD' read 'ACC_F0_B…'."""
        ask = self._card_ask()
        self._cards.cell = QSize(ask)
        em = QFontMetricsF(self.listw.font()).horizontalAdvance("M")
        grid = QSize(max(CARD_ICON + _CARD_MARGIN_W, ask.width() + round(em)), ask.height())
        if grid != self.listw.gridSize():
            self.listw.setGridSize(grid)

    # ------------------------------------------------------------------ fill + filters
    def _refill(self, *_a):
        keep = widgets.current_data(self.listw)
        grp = GROUPS[self.group.currentIndex()][1]
        self._entries, hidden = filter_models(self.q.text().strip(), grp,
                                              field_only=self.field_only.isChecked(),
                                              hide_absent=self.no_geo.isChecked(),
                                              absent=self._absent)
        self.listw.clear()
        self._rows = {}
        for m in self._entries:
            self._rows[m.name] = widgets.add_row(
                self.listw, _card_label(m), data=m.name, tooltip=f"{m.name}  ·  id {m.id}",
                align=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, icon=self._icon_for(m.name))
        if keep is not None and keep in self._rows:      # a live absent-set update must not steal the pick
            self.listw.setCurrentRow(self._rows[keep])
        note = f"  ·  {hidden} with no geometry hidden" if hidden else ""
        off = "" if thumbs_mod.enabled() else "  ·  previews off"
        self.info.setText(f"{len(self._entries)} model(s){note}{off}")
        self._scroll_timer.start()               # request the (new) visible set once the layout settles

    def _icon_for(self, name) -> QIcon:
        ic = self._icons.get(name)
        if ic is not None:
            return ic
        png = self.thumbs.cached(name) if self.thumbs is not None else None
        if png:
            ic = QIcon(png)                      # FILE-BACKED: decoded on first paint, not here
            self._icons[name] = ic               # memo ONLY real art -- a blank must not mask a late render
            return ic
        return self._blank_icon

    def _request_visible(self):
        """Enqueue renders for the cards in (or one row shy of) the viewport -- never the whole list."""
        if self.thumbs is None or not thumbs_mod.enabled():
            return
        vp = self.listw.viewport().rect().adjusted(0, -CARD_ICON, 0, CARD_ICON)
        n = 0
        for name, row in self._rows.items():
            if n >= _VISIBLE_BATCH:
                break
            r = self.listw.visualRect(self.listw.model().index(row, 0))
            if r.isValid() and r.intersects(vp):
                if self.thumbs.cached(name) is None:
                    self.thumbs.request(name)
                    n += 1
            elif r.isValid() and r.top() > vp.bottom():
                break                            # items lay out in row order -- past the fold, done

    # ------------------------------------------------------------------ async arrivals
    def _thumb_ready(self, name, png):
        self._update_render_btn()
        row = self._rows.get(name)
        if row is None:
            return
        # EAGER, as the Models list's arrivals are: a preview can be RE-rendered over the same path
        # (after Clear the preview cache), and a file-backed icon could serve Qt's stale decode of it.
        ic = QIcon(QPixmap(png))
        self._icons[name] = ic
        self.listw.item(row).setIcon(ic)            # a temporary, released at once

    def _thumb_missed(self, name):
        """A render landed as a miss: if the sidecar says UNSHIPPED, grow the absent set (and re-filter
        live when the hide toggle is on). A plain miss (no install) writes no sidecar and changes nothing."""
        self._update_render_btn()
        m = catalog.model(name)
        meta = thumbcache.model_thumb_meta(m.id) if m else None
        if not (meta and meta.get("absent")):
            return
        if m.id in self._absent:
            return
        self._absent.add(m.id)
        if self.no_geo.isChecked() and name in self._rows:
            self._refill()

    # ------------------------------------------------------------------ render all
    def _update_render_btn(self):
        """'Render all previews', or 'Stop rendering (N to go)' while the service's bulk lane has work
        waiting -- whoever started it (this dialog, an earlier one, or the Models tab)."""
        if self.render_btn is None:
            return
        left = self.thumbs.bulk_pending()
        self.render_btn.setText(f"Stop rendering ({left} to go)" if left else _RENDER_ALL)

    def on_render_all(self):
        """Toggle the background warm-up: queue every un-rendered model (known no-geometry ids
        skipped -- a guaranteed miss) behind the interactive requests, or stop it."""
        if self.render_btn is None:
            return
        if self.thumbs.bulk_pending():
            n = self.thumbs.cancel_bulk()
            self.info.setText(f"Stopped — {n} preview{'' if n == 1 else 's'} left unrendered. "
                              "What already rendered stays.")
        else:
            n = self.thumbs.request_many(unrendered_names(self.thumbs, self._absent))
            self.info.setText(f"Rendering {n} preview{'' if n == 1 else 's'} in the background."
                              if n else "Every model's preview is already rendered.")
        self._update_render_btn()

    # ------------------------------------------------------------------ selection
    def _describe(self, row):
        name = widgets.row_data(self.listw, row)
        if name is None:
            return
        m = catalog.model(name)
        if m is None:
            return
        bits = [f"{m.name}  ·  id {m.id}", m.kind, f"group {m.group} / form {m.form}"]
        if m.field:
            bits.append("field-placeable")
        if m.id in self._absent:
            bits.append("no geometry on disc")
        self.info.setText("  ·  ".join(bits))

    def card(self, name):
        """Model ``name``'s card row as a TEMPORARY item (for a reader: its icon, its text), or None when
        the current filter hides it. Never keep it -- see ``_rows``."""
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

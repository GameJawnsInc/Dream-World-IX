"""List and card fences, batch 9 (GUI audit leftovers): the three px-capped lists, and the card pickers' captions.

* L1 -- three capped lists were still capped in px: the Models tab's clip list (150px before a fill, then
  ``row_h * 5 + chrome`` in ``_refill_clips``), the Sounds tab's where-used list (130px, then
  ``row_h * min(places, 5) + chrome``) and the Summons tab's palette list (a px sum with a guessed chrome, set
  once per load). Each showed a cut last row at some text size or before its first fill, and none re-derived
  when the dial moved. ``widgets.WholeRowList`` (batch 8, the ledgers) takes an optional cap now --
  ``at_most=True`` stands ``min(count, rows)`` whole rows, at least one -- and all three lists stand on it.
  The clip list keeps the height its whole inventory earns while its filter narrows the rows
  (``set_min_rows``), so typing in the filter does not move the transport row.
* L2 -- in both card pickers a card's caption started right under its OWN art, so a card whose art is
  shorter than the box (a wide room, a squat model) printed its caption higher than a card with no art yet
  (whose blank placeholder fills the box): two baselines in one row. ``modelcards.ArtBoxDelegate`` lays every
  card's art out in the whole box -- the art is painted centred in it -- and both pickers install it.

Offscreen widths are fiction (the offscreen font DB is a stub), so every geometry fence here reads live
numbers off the widget it judges: a list's viewport against its OWN row height (its delegate, its font, its
sheet) at 100/125/150 and across a live dial change; a caption's rect as the card's own delegate and style
lay it out for painting, card against card. The pixels are ``models:cliplist``, ``sounds:list``,
``sounds:places`` (the where-used list at its cap), ``summons:recolour``, ``cards:fields-rendering`` and
``cards:models-rendering`` (gui_snap, native) at --scale 100 and 150.

The lane's adversarial review (fenced at the bottom of this file):

* A fill re-measured row 0 once PER ROW: each insert (and each of the removals PySide's ``clear()`` makes)
  re-fitted the list, so a 416-clip fill measured ~625 times and each filter keystroke on Zidane cost a 60 Hz
  frame. The list now re-fits only when the answer can change -- row 0 changed, or the count moved the rows
  shown -- so a fill measures a fixed few times, however many rows it adds.
* ``sounds:list`` selects a one-place track, so the capped where-used list was never in a snap:
  ``sounds:places`` selects a track the fixture names in seven places (``test_workspace_sounds.places_map``).
* WholeRowList's docstring said its row was measured "as ``ModelsDoc._refill_clips`` measures it", after
  this lane deleted that measurement: ``row_height`` is the one place, and the call sites hold none.
* Two reviewers asked whether the clip list may stand fewer than five rows (a model with three clips) and keep
  empty rows under a narrowed filter. Both are the row's own design: L1 asks for ``min(count, cap)`` rows, and
  the filter floor (``set_min_rows``) is the inventory's room, so typing never moves the page -- fenced above
  by ``test_the_clip_list_shows_whole_rows_up_to_its_cap`` and ``test_filtering_the_clips_does_not_move_the_page``.

The merged batch's review (K5, fenced last): at 150% the model card picker cut names short ('ACC_F0_B…'),
because its cell was the art's width plus a px constant, deaf to the dial -- and the grid lists every card at ONE
size, Qt's from a single card, so a name wider than that card's was cut whatever the cell. Every model card now
asks the widest catalog name's size at the live font (``ArtBoxDelegate.cell``, re-derived on a dial change) and
the cell holds it -- measured with REAL fonts in a native child at 100/125/150% and back. (The field cards keep
their art-wide cell: a design call, see the fence.)

Nothing here reads the developer's machine: every install lookup answers "no game" (``_no_real_install``),
the prefs file and the kit cache live under ``tmp_path``, thumbnails and audio are off, the Sounds and
Summons tabs run on their own test doubles (no catalog read, no container read, no player), and every
widget is parked by ``qt_drain`` (THE GC-CHILD LAW).
"""
from __future__ import annotations

import ast
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
os.environ.setdefault("FF9MAPKIT_NO_AUDIO", "1")

from PySide6.QtCore import QObject, QSize, Qt, Signal                       # noqa: E402
from PySide6.QtGui import QColor, QIcon, QPixmap                            # noqa: E402
from PySide6.QtWidgets import (QApplication, QListWidgetItem, QStyle,  # noqa: E402
                               QStyleOptionViewItem, QVBoxLayout, QWidget)

from ff9mapkit import catalog, config, prefs, soundcat                      # noqa: E402
from ff9mapkit.editor import jobs                                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette                             # noqa: E402
from ff9mapkit.workspace import (                                           # noqa: E402
    fieldcards, modelcards, modelsdoc, soundsdoc, style, summonsdoc, widgets,
)

from tests import test_workspace_sounds as TS                               # noqa: E402
from tests import test_workspace_summons as TSU                             # noqa: E402

_SCALES = (100, 125, 150)
_MANY_CLIPS = 8                                  # GEO_MAIN_F0_VIV: hundreds of clips (the filter shows)
_THREE_CLIPS = 262                               # GEO_ACC_F0_CBH: three
_NO_CLIPS = 697                                  # GEO_MON_B3_201: none catalogued


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch, tmp_path):
    """NEVER THE REAL INSTALL: every install lookup answers "no game" (tests/test_worldforest.py's pin), the
    deploy target is a fixture, prefs and the kit cache live under ``tmp_path``."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.delenv("FF9_REPO", raising=False)
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root: ("FF9CustomMap", None))
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "kitdata"))


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets are parked HERE, never freed by a forced GC pass mid-test (THE GC-CHILD LAW's teardown half)."""
    yield
    qt_drain()


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


def _sheet_host(scale):
    """THE APP SHEET, WHERE THE APP PUTS IT: on a host window (the shape of test_workspace_media_cards_b8's)."""
    host = QWidget()
    host.setStyleSheet(style.qss(pick_palette("dark"), scale=scale))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    assert not QApplication.instance().styleSheet(), "an app-wide sheet would measure the wrong cascade"
    return host


def _dial(app, host, scale):
    """A live text-size change: the shell re-renders the sheet and rebuilds nothing."""
    host.setStyleSheet(style.qss(pick_palette("dark"), scale=scale))
    _pump(app)


def _host_doc(app, host, doc, w=1100, h=1800):
    QVBoxLayout(host).addWidget(doc)
    host.resize(w, h)
    host.show()
    _pump(app)
    return doc


# ============================================================================ L1: whole rows, capped
def _rows_seen(lst):
    """(rows wholly in the viewport, rows cut by its bottom edge), from each row's real rect."""
    lst.scrollToTop()
    vp = lst.viewport().height()
    whole = cut = 0
    for i in range(lst.count()):
        r = lst.visualItemRect(lst.item(i))
        if r.top() + r.height() <= vp:
            whole += 1
        elif r.top() < vp:
            cut += 1
    return whole, cut


def _assert_rows(lst, k, tag):
    """The list holds EXACTLY ``k`` whole rows plus its frame, measured from its own live row: the first
    row's hint (its delegate, font and sheet), or for an empty list a one-line probe row's."""
    row_h = lst.sizeHintForRow(0) if lst.count() else widgets.probe_item_size(lst, "Xg").height()
    assert row_h > 0, f"{tag}: premise -- a row to measure"
    vp = lst.viewport().height()
    bar = lst.horizontalScrollBar()
    bar_h = bar.height() if bar.isVisible() else 0
    assert vp == k * row_h, f"{tag}: the viewport is {vp}px, {k} rows of {row_h}px are {k * row_h}px"
    assert lst.height() == k * row_h + 2 * lst.frameWidth() + bar_h, \
        f"{tag}: the list is {lst.height()}px, {k} rows and its frame are {k * row_h + 2 * lst.frameWidth()}px"
    if lst.count():
        painted = {lst.visualItemRect(lst.item(i)).height() for i in range(lst.count())}
        assert painted == {row_h}, f"{tag}: rows are painted {sorted(painted)}px tall, the list measures {row_h}px"
        whole, cut = _rows_seen(lst)
        assert cut == 0, f"{tag}: a {vp}px viewport over {row_h}px rows cuts the last one ({whole} whole + a cut)"
        assert whole == min(k, lst.count()), f"{tag}: {whole} whole rows shown, {min(k, lst.count())} expected"


# ---- the three call sites, each built the way its tab builds it
class _StubModelThumbs(QObject):
    ready = Signal(str, str)
    missed = Signal(str)

    def cached(self, name):
        return None

    def request(self, name):
        return None

    def bulk_pending(self):
        return 0

    def cancel_bulk(self):
        pass

    def invalidate(self):
        pass


def _models_doc(app, host):
    from tests.test_anim_preview import _StubAnimFrames      # the full frame-service surface, no worker
    doc = modelsdoc.ModelsDoc(pick_palette("dark"), ".", run=lambda *a, **k: True,
                              model_thumbs=_StubModelThumbs(), anim_frames=_StubAnimFrames())
    return _host_doc(app, host, doc)


def _show_clips(app, doc, geo_id):
    """The Models tab's own call site: the selected model's clip inventory into the list."""
    doc._current = catalog.model(geo_id)
    doc._refill_clips(doc._current)
    _pump(app)
    return doc.clip_list


def _sounds_doc(app, host, tmp_path):
    sm = TS.places_map()                                  # the fixture owner's: gui_snap's sounds:places too
    doc = TS.make_doc(tmp_path, catalog_fn=lambda force: sm)
    return _host_doc(app, host, doc)


def _summons_doc(app, host, tmp_path):
    doc = TSU.make_doc(tmp_path)
    _host_doc(app, host, doc)
    assert doc.select(TSU.RAMUH)
    _pump(app)
    return doc


@pytest.mark.parametrize("scale", _SCALES)
def test_the_clip_list_shows_whole_rows_up_to_its_cap(app, scale):
    host = _sheet_host(scale)
    doc = _models_doc(app, host)
    lst = _show_clips(app, doc, _MANY_CLIPS)
    assert lst.count() > modelsdoc._CLIP_ROWS, "premise: more clips than the list has rows"
    _assert_rows(lst, modelsdoc._CLIP_ROWS, f"clips, many, {scale}%")
    lst = _show_clips(app, doc, _THREE_CLIPS)
    assert lst.count() == 3, "premise: a model with three clips"
    _assert_rows(lst, 3, f"clips, three, {scale}%")
    lst = _show_clips(app, doc, _NO_CLIPS)
    assert lst.count() == 0, "premise: a model with no clips catalogued"
    _assert_rows(lst, 1, f"clips, none, {scale}%")            # at least one row's room, never a cut one


@pytest.mark.parametrize("scale", _SCALES)
def test_the_where_used_list_shows_whole_rows_up_to_its_cap(app, tmp_path, scale):
    host = _sheet_host(scale)
    doc = _sounds_doc(app, host, tmp_path)
    try:
        assert doc.select("music", TS.PLACES_MUSIC)
        _pump(app)
        assert doc.places.isVisible() and doc.places.count() == 7, "premise: seven places, more than the cap"
        _assert_rows(doc.places, soundsdoc._PLACE_ROWS, f"places, seven, {scale}%")
        assert doc.select("sfx", 633)
        _pump(app)
        assert doc.places.count() == 2, "premise: a sound named in two places"
        _assert_rows(doc.places, 2, f"places, two, {scale}%")
    finally:
        doc.shutdown()


@pytest.mark.parametrize("scale", _SCALES)
def test_the_palette_list_shows_whole_rows_up_to_its_cap(app, tmp_path, scale):
    host = _sheet_host(scale)
    doc = _summons_doc(app, host, tmp_path)
    lst = doc.pal_list
    n = len(doc.loaded().palettes)
    assert lst.isVisible() and lst.count() == n < summonsdoc._PAL_ROWS, "premise: fewer palettes than the cap"
    _assert_rows(lst, n, f"palettes, {n}, {scale}%")
    swatch = lst.item(0).icon()                           # past the cap, each extra row shaped like a real one
    for i in range(summonsdoc._PAL_ROWS + 2 - n):
        lst.addItem(QListWidgetItem(swatch, f"extra palette {i}"))
    _pump(app)
    _assert_rows(lst, summonsdoc._PAL_ROWS, f"palettes, past the cap, {scale}%")


def test_all_three_lists_follow_a_live_text_size_change(app, tmp_path):
    """The tabs are NOT rebuilt when the dial moves (the shell re-renders the sheet), so a height computed
    once per fill would be the defect again, one change later."""
    m_host, s_host, p_host = _sheet_host(100), _sheet_host(100), _sheet_host(100)
    mdoc = _models_doc(app, m_host)
    clips = _show_clips(app, mdoc, _MANY_CLIPS)
    sdoc = _sounds_doc(app, s_host, tmp_path / "sounds")
    pdoc = _summons_doc(app, p_host, tmp_path / "summons")
    try:
        assert sdoc.select("music", TS.PLACES_MUSIC)
        _pump(app)
        lists = (("clips", clips, modelsdoc._CLIP_ROWS), ("places", sdoc.places, soundsdoc._PLACE_ROWS),
                 ("palettes", pdoc.pal_list, len(pdoc.loaded().palettes)))
        before = {tag: lst.height() for tag, lst, _k in lists}
        for host in (m_host, s_host, p_host):
            _dial(app, host, 150)
        for tag, lst, k in lists:
            _assert_rows(lst, k, f"{tag} 100 -> 150")
            assert lst.height() > before[tag], f"the {tag} list did not grow with the dial"
        for host in (m_host, s_host, p_host):
            _dial(app, host, 125)
        for tag, lst, k in lists:
            _assert_rows(lst, k, f"{tag} 150 -> 125")
    finally:
        sdoc.shutdown()


def test_an_empty_clip_list_already_stands_at_the_height_one_clip_fills_to(app):
    """Before its first fill the clip list was a 150px box, whatever the rows measure (a cut row's worth at
    some rungs); now it stands one whole row tall, and a one-clip model does not move it."""
    host = _sheet_host(150)
    doc = _models_doc(app, host)
    lst = doc.clip_list
    assert lst.count() == 0, "premise: nothing selected yet"
    _assert_rows(lst, 1, "clips before any fill, 150%")
    empty = lst.height()
    one = next(m.id for m in catalog.all_models() if len(catalog.clip_inventory(m.id)) == 1)
    _show_clips(app, doc, one)
    assert lst.count() == 1 and lst.height() == empty, f"the list jumped {empty} -> {lst.height()}px on its fill"


def test_filtering_the_clips_does_not_move_the_page(app):
    """The clip list keeps the height its whole inventory earns while the filter narrows it (``set_min_rows``
    at the call site): a list that shrank to the matches would pull the transport row up under the pointer
    with each keystroke."""
    host = _sheet_host(125)
    doc = _models_doc(app, host)
    lst = _show_clips(app, doc, _MANY_CLIPS)
    assert doc.clip_filter.isVisibleTo(doc), "premise: the filter shows for a long inventory"
    full = lst.height()
    first = lst.item(0).text()
    doc.clip_filter.setText(first)                        # one row's own label: one or two matches
    _pump(app)
    assert 0 < lst.count() < modelsdoc._CLIP_ROWS, f"premise: the filter narrowed to a few rows ({lst.count()})"
    assert lst.height() == full, f"the filter moved the list {full} -> {lst.height()}px"
    _assert_rows(lst, modelsdoc._CLIP_ROWS, "clips, filtered, 125%")


def test_the_capped_lists_are_whole_row_lists(app, tmp_path):
    """THE CALL-SITE LAW: the cap is a ``WholeRowList(at_most=True)`` at each of the three call sites, at the
    tab's own cap -- a mechanism the lists did not stand on would leave the px caps live."""
    hosts = [_sheet_host(100) for _ in range(3)]          # held: a dropped host takes its doc with it
    mdoc = _models_doc(app, hosts[0])
    sdoc = _sounds_doc(app, hosts[1], tmp_path / "sounds")
    pdoc = _summons_doc(app, hosts[2], tmp_path / "summons")
    try:
        for tag, lst, cap in (("clips", mdoc.clip_list, modelsdoc._CLIP_ROWS),
                              ("places", sdoc.places, soundsdoc._PLACE_ROWS),
                              ("palettes", pdoc.pal_list, summonsdoc._PAL_ROWS)):
            assert isinstance(lst, widgets.WholeRowList), f"the {tag} list is not a WholeRowList"
            assert lst._at_most and lst._rows == cap, f"the {tag} list is not capped at {cap} rows"
    finally:
        sdoc.shutdown()


@pytest.mark.parametrize("count,shown", ((0, 1), (1, 1), (3, 3), (5, 5), (9, 5)))
def test_a_capped_list_stands_min_count_cap_whole_rows_at_least_one(app, count, shown):
    host = _sheet_host(125)
    lst = widgets.WholeRowList(5, at_most=True)
    _host_doc(app, host, lst, 600, 800)
    lst.addItems([f"row {i}" for i in range(count)])
    _pump(app)
    assert lst.shown_rows() == shown
    _assert_rows(lst, shown, f"{count} rows under a cap of 5")
    lst.set_min_rows(4)                                   # a floor holds whatever the count, never past the cap
    _pump(app)
    _assert_rows(lst, max(4, shown), f"{count} rows, floor 4")


def test_an_uncapped_list_still_stands_at_its_rows(app):
    """The batch-8 ledgers' contract is unchanged: without ``at_most`` the list is ``rows`` tall at any count."""
    host = _sheet_host(100)
    lst = widgets.WholeRowList(5)
    _host_doc(app, host, lst, 600, 800)
    lst.addItems(["one", "two"])
    _pump(app)
    _assert_rows(lst, 5, "an uncapped list of two rows")


# ============================================================================ L2: one caption line per row of cards
_PICKERS = {
    "fields": (lambda host: fieldcards.FieldCardPicker(host, pick_palette("dark"), None),
               QSize(fieldcards.CARD_W, fieldcards.CARD_H)),
    "models": (lambda host: modelcards.ModelCardPicker(host, pick_palette("dark"), None),
               QSize(modelcards.CARD_ICON, modelcards.CARD_ICON)),
}


def _picker(app, host, kind):
    dlg = _PICKERS[kind][0](host)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _pump(app)
    return dlg


def _laid_out(lw, row):
    """(caption rect, art rect) of one card, relative to its cell, as its OWN delegate and style lay it out
    for painting -- the same initStyleOption + subElementRect calls the paint goes through."""
    idx = lw.model().index(row, 0)
    opt = QStyleOptionViewItem()
    lw.initViewItemOption(opt)
    opt.rect = lw.visualRect(idx)
    lw.itemDelegate().initStyleOption(opt, idx)
    text = lw.style().subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, lw)
    art = lw.style().subElementRect(QStyle.SubElement.SE_ItemViewItemDecoration, opt, lw)
    return text.translated(-opt.rect.topLeft()), art.translated(-opt.rect.topLeft())


def _art(box, w_frac, h_frac):
    pm = QPixmap(int(box.width() * w_frac), int(box.height() * h_frac))
    pm.fill(QColor(200, 40, 40))
    return QIcon(pm)


@pytest.mark.parametrize("kind", tuple(_PICKERS))
@pytest.mark.parametrize("scale", (100, 150))
def test_every_card_caption_starts_on_one_line_whatever_its_art(app, scale, kind):
    """Card 0 gets WIDE art (fitted, it is well short of the box), card 1 keeps the no-art placeholder, card 2
    has no icon at all, card 3 art that fills the box: every caption starts at the same y, below the whole box."""
    host = _sheet_host(scale)
    dlg = _picker(app, host, kind)
    box = _PICKERS[kind][1]
    try:
        lw = dlg.listw
        assert lw.count() >= 4, "premise: cards to compare"
        lw.item(0).setIcon(_art(box, 2.0, 0.5))           # twice as wide as the box: a quarter of its height
        lw.item(2).setIcon(QIcon())
        lw.item(3).setIcon(_art(box, 1.0, 1.0))
        _pump(app)
        laid = [_laid_out(lw, i) for i in range(4)]
        tops = [text.top() for text, _art_r in laid]
        assert len(set(tops)) == 1, f"{kind} {scale}%: captions start at {tops} (wide art, no art, no icon, full art)"
        for i, (text, art_r) in enumerate(laid):
            assert art_r.height() == box.height(), \
                f"{kind} {scale}%: card {i}'s art box is {art_r.height()}px of the {box.height()}px box"
            assert text.top() >= art_r.bottom(), f"{kind} {scale}%: card {i}'s caption overlaps its art box"
    finally:
        dlg.reject()


@pytest.mark.parametrize("kind", tuple(_PICKERS))
def test_a_short_art_card_asks_the_same_cell_as_the_probe(app, kind):
    """The cell is fitted from a full-box probe card (batch 8, ``_card_ask``); a short-art card must ask the
    same, or the probe and the cards disagree about where the caption is."""
    host = _sheet_host(125)
    dlg = _picker(app, host, kind)
    box = _PICKERS[kind][1]
    try:
        lw = dlg.listw
        lw.item(0).setIcon(_art(box, 2.0, 0.5))
        _pump(app)
        opt = QStyleOptionViewItem()
        lw.initViewItemOption(opt)
        short = lw.itemDelegate().sizeHint(opt, lw.model().index(0, 0)).height()
        assert short == dlg._card_ask().height() == lw.gridSize().height(), \
            f"{kind}: a short-art card asks {short}px, the cell is {lw.gridSize().height()}px"
    finally:
        dlg.reject()


# ============================================================================ the lane's review
_REPO = Path(__file__).resolve().parents[2]


class _Measures:
    """Counts one list's row measurements -- ``row_height``, the one place a WholeRowList measures its row --
    on the INSTANCE (the class and every other list are untouched), and takes the counter off again on exit:
    an instance attribute closing over its own list is a cycle, and THE GC-CHILD LAW wants none left behind."""

    def __init__(self, lst):
        self.lst, self.n = lst, 0

    def __enter__(self):
        measure, lst = type(self.lst).row_height, self.lst

        def counted():
            self.n += 1
            return measure(lst)
        lst.row_height = counted
        return self

    def __exit__(self, *exc):
        del self.lst.row_height
        return False


def test_a_clip_fill_measures_its_row_a_fixed_number_of_times_not_once_per_row(app):
    """THE CALL SITE: every clip-filter keystroke clears the list and re-adds each matching row, and each
    insert (and each removal PySide's ``clear()`` makes) re-measured row 0 through the style sheet -- ~625
    measures for a fill of hundreds, 15-25 ms natively, for an answer the first insert already had. A fill
    of every clip now measures exactly as often as a fill of one or two."""
    host = _sheet_host(125)
    doc = _models_doc(app, host)
    lst = _show_clips(app, doc, _MANY_CLIPS)
    n_all = lst.count()
    assert n_all > 100, "premise: a model with hundreds of clips"
    with _Measures(lst) as narrow:
        doc.clip_filter.setText(lst.item(0).text())       # a keystroke's refill: hundreds out, a few in
    assert 0 < lst.count() < modelsdoc._CLIP_ROWS, "premise: the filter narrowed the rows"
    with _Measures(lst) as full:
        doc.clip_filter.clear()                           # every clip back: hundreds of inserts
    assert lst.count() == n_all, "premise: the cleared filter re-added every clip"
    assert full.n == narrow.n, \
        f"a fill of {n_all} rows measured the row {full.n} times, a fill of a few {narrow.n}: it grows with the rows"
    assert full.n <= 3, f"a fill measured the row {full.n} times (a removal, the reset and row 0 are three)"
    with _Measures(lst) as refill:
        doc._refill_clips(doc._current)                   # the whole call site: the floor, then the fill
    assert refill.n <= 4, f"a refill of {n_all} clips measured the row {refill.n} times"
    _pump(app)
    _assert_rows(lst, modelsdoc._CLIP_ROWS, "clips after the counted refills, 125%")


def test_a_capped_list_measures_only_when_its_answer_can_change(app):
    """The widget's contract: row 0 is the one row measured, so past it an insert measures only while the
    count still moves the rows shown (below the cap), and a new text on any other row measures nothing."""
    host = _sheet_host(125)
    lst = widgets.WholeRowList(5, at_most=True)
    _host_doc(app, host, lst, 600, 800)
    with _Measures(lst) as up_to_cap:
        for i in range(5):
            lst.addItem(f"row {i}")
    assert up_to_cap.n == 5, f"the first five rows measured {up_to_cap.n} times (one per row shown)"
    with _Measures(lst) as past_cap:
        for i in range(5, 300):
            lst.addItem(f"row {i}")
    assert past_cap.n == 0, f"295 rows past the cap measured the row {past_cap.n} times"
    with _Measures(lst) as other_rows:
        for i in range(1, 300, 7):
            lst.item(i).setText(f"renamed {i}")
        lst.takeItem(150)
    assert other_rows.n == 0, f"changes past row 0 measured the row {other_rows.n} times"
    with _Measures(lst) as row0:
        lst.item(0).setText("renamed 0")
    assert row0.n == 1, f"a new text on row 0 measured {row0.n} times"
    _pump(app)
    _assert_rows(lst, 5, "300 rows under a cap of 5, after the counted edits")


def _not_stale(lst, tag):
    """The height the list stands at IS the answer its live rows give now -- checked before any event runs,
    because the fit is synchronous: what the gate skips must never be an answer that moved."""
    assert lst.minimumHeight() == lst.maximumHeight() == lst.fit_height(),         f"{tag}: the list stands {lst.height()}px (min {lst.minimumHeight()}), its rows now say {lst.fit_height()}px"


def test_a_change_to_row_0_still_refits_the_list(app):
    """The guard on the gate. Every row dressed with a tall icon AFTER the fill, the last row first, so row 0
    is dressed last (the palette list adds blank rows and dresses them after): the fit must come from row 0's
    change. Then a plain row put in front of the tall ones, and taken away again: an insert or a removal AT
    row 0 hands the measure to another row, whatever the count."""
    host = _sheet_host(125)
    lst = widgets.WholeRowList(5, at_most=True)
    _host_doc(app, host, lst, 600, 800)
    lst.addItems([f"row {i}" for i in range(20)])
    _pump(app)
    _assert_rows(lst, 5, "20 plain rows")
    plain = lst.height()
    tall = QPixmap(12, 3 * lst.sizeHintForRow(0))
    tall.fill(QColor(40, 160, 40))
    lst.setIconSize(tall.size())
    for i in reversed(range(lst.count())):
        lst.item(i).setIcon(QIcon(tall))
        _not_stale(lst, f"row {i} dressed")
    _pump(app)
    _assert_rows(lst, 5, "every row given a tall icon, row 0 last")
    dressed = lst.height()
    assert dressed > plain, "dressing row 0 did not re-fit the list"
    lst.insertItem(0, QListWidgetItem("a plain row in front"))
    _not_stale(lst, "a plain row inserted at row 0")
    assert lst.height() < dressed, "a plain row 0 left the list at the tall rows' height"
    lst.takeItem(0)
    _not_stale(lst, "the plain row 0 taken away")
    _pump(app)
    _assert_rows(lst, 5, "the tall rows again")
    assert lst.height() == dressed


def test_the_row_is_measured_in_one_place(app):
    """WholeRowList's docstring named ``ModelsDoc._refill_clips`` as where the row is measured, after this lane
    removed that measurement: a docstring pointing at code that is gone. ``row_height`` is the one place --
    and none of the three call sites measures a row or caps its list in px of its own."""
    doc = widgets.WholeRowList.__doc__
    assert "_refill_clips" not in doc, "WholeRowList's docstring still cites _refill_clips as measuring its row"
    assert ":meth:`row_height` is the ONE place" in doc, "WholeRowList's docstring does not name its one measure"
    for mod in (modelsdoc, soundsdoc, summonsdoc):
        src = inspect.getsource(mod)
        for word in ("sizeHintForRow", "setMaximumHeight"):
            assert word not in src, f"{mod.__name__} measures or caps a list itself ({word})"


def test_gui_snap_has_a_where_used_list_at_its_cap():
    """``sounds:list`` selects a track named in ONE place, so the capped list (more places than rows, a
    scroll) was never in a snap. ``sounds:places`` selects the fixture's seven-place track. Structural on
    purpose: gui_snap repoints LOCALAPPDATA at import and refuses offscreen, so it is never imported here."""
    tree = ast.parse((_REPO / "tools" / "gui_snap.py").read_text(encoding="utf-8"))
    states = next(n.value for n in ast.walk(tree) if isinstance(n, ast.Assign)
                  and any(getattr(t, "id", None) == "SOUND_STATES" for t in n.targets))
    assert "places" in ast.literal_eval(states), "gui_snap has no sounds:places state"
    fn = ast.unparse(next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "snap_sounds"))
    assert "fx.places_map()" in fn and "fx.PLACES_MUSIC" in fn, \
        "sounds:places does not render the fixture's many-place track"
    groups = soundcat.places(TS.places_map(), "music", TS.PLACES_MUSIC)
    assert len(groups) > soundsdoc._PLACE_ROWS, \
        f"the fixture's track is named in {len(groups)} places, not more than the list's {soundsdoc._PLACE_ROWS} rows"


# ============================================================== K5: a model card holds its whole name, natively
# The child pins the machine first: the game is an EMPTY tmp folder with the fall-through closed, LOCALAPPDATA and
# TEMP are inside the test's tmp folder, previews are off (no preview cache is read). It builds the real picker on
# a host carrying the app's sheet, turns the dial LIVE (100 -> 125 -> 150 -> 100), and at each rung finds the
# catalog's widest card name in the grid's own font -- its own measure, not the picker's -- lists that card, and
# reads what a card showing it NEEDS from a plain styled delegate (the style and sheet's own size for the text,
# the art box and the padding), against the rect the grid paints the card in and the cell.
_CARDS_CHILD = r'''
import json, os, sys, tempfile
from pathlib import Path
os.environ.pop("QT_QPA_PLATFORM", None)
TMP = Path(sys.argv[1])
for var in ("TEMP", "TMP"):
    os.environ[var] = str(TMP)
tempfile.tempdir = None
os.environ["LOCALAPPDATA"] = str(TMP / "localappdata")
os.environ["FF9MAPKIT_NO_THUMBS"] = "1"
(TMP / "game").mkdir(exist_ok=True)
os.environ["FF9_GAME_PATH"] = str(TMP / "game")
sys.path.insert(0, os.getcwd())
from ff9mapkit import config
config._read_user_config = lambda: {}
for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
    setattr(config, probe, lambda: [])
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import QApplication, QStyledItemDelegate, QStyleOptionViewItem, QWidget
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit import catalog
from ff9mapkit.editor.theme import pick_palette
from ff9mapkit.workspace import modelcards, style
pal = pick_palette("dark")
names = sorted({(m.name[4:] if m.name.startswith("GEO_") else m.name) for m in catalog.all_models()})
host = QWidget()
host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
host.setStyleSheet(style.qss(pal, scale=100))
dlg = modelcards.ModelCardPicker(host, pal, None)
dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
dlg.show()
app.processEvents()
plain = QStyledItemDelegate()
seen = []
for scale in (100, 125, 150, 100):
    host.setStyleSheet(style.qss(pal, scale=scale))
    for _ in range(4):
        app.processEvents()
    lw = dlg.listw
    fm = QFontMetricsF(lw.font())
    widest = max(names, key=fm.horizontalAdvance)
    dlg.q.setText(widest)
    for _ in range(4):
        app.processEvents()
    row = next(i for i in range(lw.count()) if lw.item(i).text().split("\n")[0] == widest)
    idx = lw.model().index(row, 0)
    opt = QStyleOptionViewItem()
    lw.initViewItemOption(opt)
    need = plain.sizeHint(opt, idx)
    first = lw.visualRect(lw.model().index(0, 0))
    seen.append({"scale": scale, "font_px": lw.font().pixelSize(), "widest": widest,
                 "advance": round(fm.horizontalAdvance(widest), 1), "need": need.width(),
                 "card": lw.visualRect(idx).width(), "first": first.width(), "grid": lw.gridSize().width()})
    dlg.q.setText("")
dlg.reject()
host.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
app.processEvents()
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "seen": seen}))
'''


def _native(code, tmp_path, timeout=300):
    """Run ``code`` in a child on the NATIVE platform (offscreen stubs the font DB), cwd the kit, TEMP inside the
    test's tmp folder. Skips where no native Qt platform (or font database) comes up."""
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, timeout=timeout, env=env,
                       cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-1500:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    out = json.loads(lines[-1])
    if out["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({out['platform']})")
    assert Path(out["file"]).resolve().is_relative_to(pkg_root)
    return out


def test_every_model_card_holds_its_whole_name_at_every_rung_natively(tmp_path):
    """REAL fonts, the dial turned live 100 -> 125 -> 150 -> 100: at every rung the card holding the catalog's
    widest name is painted at least as wide as a card showing it needs (so no name is cut), every card is that
    wide (the grid's one card size), and the cell holds the card. Calibrated: at 150% the name needs more than the
    old cell (the art's width plus 44 px), the reported cut -- and the cell is back where it was at 100%."""
    out = _native(_CARDS_CHILD, tmp_path)
    seen = out["seen"]
    assert [m["scale"] for m in seen] == [100, 125, 150, 100]
    assert len({m["font_px"] for m in seen}) == 3, f"calibration: the dial moved the grid's font {seen}"
    for m in seen:
        at = f"{m['scale']}% ({m['widest']!r}, {m['advance']} px of text)"
        assert m["card"] >= m["need"], f"{at}: the card is {m['card']} px, the name needs {m['need']} px -- cut"
        assert m["first"] == m["card"], f"{at}: cards are painted at {m['first']} and {m['card']} px"
        assert m["grid"] >= m["card"], f"{at}: a {m['grid']} px cell under a {m['card']} px card"
    old = modelcards.CARD_ICON + modelcards._CARD_MARGIN_W
    at150 = next(m for m in seen if m["scale"] == 150)
    assert at150["need"] > old, f"calibration: at 150% the widest name fits the old {old} px cell {at150}"
    assert seen[0]["grid"] == seen[-1]["grid"] == old, f"the 100% cell moved, or did not come back {seen}"


def test_the_field_cards_keep_their_art_wide_cell():
    """K5's sibling, kept on purpose and said here: the field cards' cell is their art's width (168 px) plus a
    margin, and their room names are short words under wide art -- natively 1 of 818 cards is cut at 100% and 9
    at 150% ('Chocobo's Dream World', 'Path by the Pond'), each with its whole name in the card's tooltip.
    Fitting the cell to the widest room would widen EVERY card to ~278 px at 150% and cost the default window
    one or two of its four columns: whether to widen, wrap or keep the elision is the owner's design call. This
    pins that the field picker does not borrow the model picker's fitted card size by accident."""
    assert modelcards.ArtBoxDelegate.cell is None, "the shared delegate fits no card size of its own"
    assert "_widest_caption" not in vars(fieldcards.FieldCardPicker)

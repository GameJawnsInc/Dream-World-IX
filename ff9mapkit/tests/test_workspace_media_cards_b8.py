"""Media and card fences, batch 8 (GUI audit, the last batch): the Sounds tab's ffplay volume and its Name it
card, the two 'deployed in this mod folder' ledgers, and the field card picker's card cell.

* A1 -- ffplay reads its volume once, at start, so the Volume slider did nothing to a sound already playing
  until the next restart (pause, seek, loop). A settled volume change now restarts a playing child at the
  position the clock reads, once per drag (``FfplayPlayer.VOLUME_SETTLE_MS``); paused or stopped, the next
  start simply carries it. Driven through the player's process seam: no test here starts a real ffplay.
* A2 -- the Name and Tags boxes sat in two HBoxes, each starting after its OWN label, so they began at two x
  positions. One form now: both boxes share one left edge whatever their labels measure.
* A3 -- both ledgers (Build's 'Deployed here', Models' 'Deployed in this mod folder') were capped at a fixed
  170px, which cut the last visible row wherever 170 less the frame was not a whole number of rows (native:
  5.2 rows at 100%, 3.5 at 150%). ``widgets.WholeRowList`` stands at whole rows of its own font, re-derived on
  a fill, a text-size change and a scroll bar coming or going.
* A4 -- the field card picker's cell was ``CARD_H + 52`` px, deaf to the dial: at 150% a card asked 195px
  of a 170px cell (native) and its '#id' line was clipped. The cell is now the height a card asks, re-asked
  on FontChange / StyleChange.

The lane's adversarial review added:

* the model card picker had the same deaf cell (``CARD_ICON + 54`` px; native at 150% a no-art card's
  'id NNN' line was cut), and gets the same fit;
* one probe, ``widgets.probe_item_size``, now answers "how big is one item" for the ledger's row and both
  card cells (it was written twice);
* ``WholeRowList`` re-fits after its Polish too: a QFrame takes the sheet's frame only then, so a list built
  straight under a styled parent stood short until its first fill;
* the volume settle's guards are fenced: a Pause or Stop inside the settle, and a clock already past the end,
  start nothing;
* the card fences hold the cell EQUAL to a card's own ask, so a px constant cannot pass by luck at one scale.

Offscreen widths are fiction (the offscreen font DB is a stub -- it even measures "Name:" and "Tags:" the
same), so every geometry fence here compares live widgets with their OWN fonts and sheet: a viewport against
its own row height, a cell against its own card's ask and its font's line spacing, two boxes against each
other under labels of different widths. The pixels are ``sounds:naming``, ``deployed:paired`` and
``cards:fields`` (gui_snap, native) at --scale 100 and 150.

Nothing here reads the developer's machine: every install lookup answers "no game" (``_no_real_install``),
the deploy target and the ledger's scan are fixtures, the prefs file is pinned under ``tmp_path``, the kit
cache is a tmp tree, thumbnails and audio are off, and every widget is parked by ``qt_drain`` (THE GC-CHILD
LAW).
"""
from __future__ import annotations

import os
import time

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
os.environ.setdefault("FF9MAPKIT_NO_AUDIO", "1")

from PySide6.QtCore import QObject, QPoint, Qt, Signal                      # noqa: E402
from PySide6.QtGui import QFontMetricsF                                     # noqa: E402
from PySide6.QtTest import QTest                                            # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget    # noqa: E402

from ff9mapkit import config, prefs                                         # noqa: E402
from ff9mapkit.editor import jobs                                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette                             # noqa: E402
from ff9mapkit.workspace import (                                           # noqa: E402
    audioplay, fieldcards, modelcards, modelsdoc, style, widgets,
)
from ff9mapkit.workspace.builddoc import BuildDoc                           # noqa: E402

from tests.test_workspace_sounds import make_doc                            # noqa: E402

_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch, tmp_path):
    """NEVER THE REAL INSTALL: every install lookup answers "no game" (tests/test_worldforest.py's pin), the
    deploy target is a fixture, prefs and the kit cache live under ``tmp_path``."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.delenv("FF9_REPO", raising=False)          # the Build tab's dev repo is THIS checkout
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
    """THE APP SHEET, WHERE THE APP PUTS IT: on a host window (the shape of test_workspace_forms_b7's)."""
    host = QWidget()
    host.setStyleSheet(style.qss(pick_palette("dark"), scale=scale))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    assert not QApplication.instance().styleSheet(), "an app-wide sheet would measure the wrong cascade"
    return host


def _dial(app, host, scale):
    """A live text-size change: the shell re-renders the sheet and rebuilds nothing."""
    host.setStyleSheet(style.qss(pick_palette("dark"), scale=scale))
    _pump(app)


# ============================================================================ A1: ffplay hears the volume
class _FakeProc(QObject):
    """A QProcess-shaped child that records its command line and starts nothing."""
    finished = Signal(int, object)
    errorOccurred = Signal(object)

    def __init__(self, starts):
        super().__init__()
        self._starts = starts

    def start(self, program, args):
        self._starts.append([program, *args])

    def kill(self):
        pass

    def waitForFinished(self, _ms=-1):                 # noqa: N802 (QProcess's name)
        return True


def _ffplay(starts):
    return audioplay.FfplayPlayer("ffplay", process_factory=lambda: _FakeProc(starts))


def _arg(argv, flag):
    return argv[argv.index(flag) + 1]


def _wait_for(cond, ms):
    """Run the event loop until ``cond()`` holds or ``ms`` pass (PySide6's QTest has no qWaitFor)."""
    deadline = time.monotonic() + ms / 1000.0
    while not cond() and time.monotonic() < deadline:
        QTest.qWait(20)
    return cond()


def _settle(p):
    """Wait out the player's volume settle, plus slack for the event loop."""
    QTest.qWait(p.VOLUME_SETTLE_MS + 150)


def _quiet(p):
    p.shutdown()
    p._volume_settle.stop()


def test_a_volume_drag_restarts_a_playing_ffplay_once_where_the_clock_is(app, tmp_path):
    clip = tmp_path / "x.ogg"
    clip.write_bytes(b"OggS")
    starts = []
    p = _ffplay(starts)
    try:
        p.load(clip, duration_ms=84750)
        p.play()
        p.seek(30000)                                  # a restart at 30 s: the clock now counts from there
        assert len(starts) == 2 and _arg(starts[-1], "-volume") == "60", starts
        for v in (0.5, 0.45, 0.4, 0.3, 0.25):           # a drag: one value per step
            p.set_volume(v)
        assert len(starts) == 2, "a volume step restarted ffplay mid-drag (one short gap per pixel)"
        assert _wait_for(lambda: len(starts) == 3, 3000), \
            "the settled volume never reached the playing child (it plays on at 60 until the next restart)"
        assert _arg(starts[-1], "-volume") == "25", starts[-1]
        assert float(_arg(starts[-1], "-ss")) >= 30.0, f"the restart did not resume where the clock was: {starts[-1]}"
        _settle(p)
        assert len(starts) == 3, "one drag restarted ffplay more than once"
        assert p.state() == audioplay.PLAYING
    finally:
        _quiet(p)


def test_a_drag_that_comes_back_to_where_it_began_restarts_nothing(app, tmp_path):
    clip = tmp_path / "x.ogg"
    clip.write_bytes(b"OggS")
    starts = []
    p = _ffplay(starts)
    try:
        p.load(clip, duration_ms=84750)
        p.play()
        p.set_volume(0.3)
        p.set_volume(0.6)                              # back to the child's own volume before it settled
        _settle(p)
        assert len(starts) == 1, "a restart for no change is a gap for nothing"
    finally:
        _quiet(p)


def test_a_paused_ffplay_takes_the_new_volume_at_its_next_start_only(app, tmp_path):
    clip = tmp_path / "x.ogg"
    clip.write_bytes(b"OggS")
    starts = []
    p = _ffplay(starts)
    try:
        p.load(clip, duration_ms=84750)
        p.play()
        p.pause()
        p.set_volume(0.2)
        _settle(p)
        assert len(starts) == 1, "a volume change started a paused sound"
        p.play()
        assert len(starts) == 2 and _arg(starts[-1], "-volume") == "20"
    finally:
        _quiet(p)


@pytest.mark.parametrize("verb, after", (("pause", audioplay.PAUSED), ("stop", audioplay.STOPPED)))
def test_a_pause_or_stop_inside_the_volume_settle_is_the_last_word(app, tmp_path, verb, after):
    """The settle timer is already running when the user presses Pause (or Stop): when it fires, the sound
    must stay where the user put it. Without the guard the settle restarts the child by itself -- a Pause
    pressed within 250 ms of touching Volume is undone a moment later."""
    clip = tmp_path / "x.ogg"
    clip.write_bytes(b"OggS")
    starts = []
    p = _ffplay(starts)
    try:
        p.load(clip, duration_ms=84750)
        p.play()
        p.set_volume(0.2)                              # arms the settle
        assert p._volume_settle.isActive(), "premise: the settle is running when the user presses " + verb
        getattr(p, verb)()
        _settle(p)
        assert p.state() == after, f"a {verb} inside the volume settle was undone: the sound is {p.state()}"
        assert len(starts) == 1, f"the settle started ffplay again after a {verb} ({len(starts)} starts)"
        p.play()                                       # and the next start carries the new volume
        assert len(starts) == 2 and _arg(starts[-1], "-volume") == "20", starts[-1]
    finally:
        _quiet(p)


def test_a_volume_change_once_the_clock_is_past_the_end_restarts_nothing(app, tmp_path):
    """The clock is an estimate; once it reads past the sound's length the child is finishing on its own. A
    restart there would be an ffplay seeked past the end of the file: a start for nothing."""
    clip = tmp_path / "x.ogg"
    clip.write_bytes(b"OggS")
    starts = []
    p = _ffplay(starts)
    try:
        p.load(clip, duration_ms=100)                  # shorter than the settle: it fires past the end
        p.play()
        p.set_volume(0.2)
        _settle(p)
        assert p.position() >= p.duration(), "premise: the clock reads past the end when the settle fires"
        assert p.state() == audioplay.PLAYING, "premise: the child has not reported its end yet"
        assert len(starts) == 1, f"a volume change past the end restarted ffplay at {_arg(starts[-1], '-ss')}s"
    finally:
        _quiet(p)


def test_the_sounds_volume_slider_reaches_a_sound_ffplay_is_playing(app, tmp_path):
    """THE CALL SITE: the Sounds tab's slider -> the tier that needed it."""
    starts = []
    d = make_doc(tmp_path, player=lambda: _ffplay(starts))
    try:
        d.select("music", 9)
        d.play_btn.click()
        assert len(starts) == 1 and _arg(starts[0], "-volume") == "60", starts
        d.volume.setValue(25)
        assert _wait_for(lambda: len(starts) == 2, 3000), "the Volume slider did nothing to the playing sound"
        assert _arg(starts[-1], "-volume") == "25"
        assert d.t_players[0].state() == audioplay.PLAYING
    finally:
        d.shutdown()
        for p in d.t_players:
            p._volume_settle.stop()


# ============================================================================ A2: Name and Tags on one edge
def _label_for(doc, edit):
    return next(lb for lb in doc.findChildren(QLabel) if lb.buddy() is edit)


@pytest.mark.parametrize("scale", (100, 150))
def test_the_name_and_tags_boxes_share_one_left_edge(app, tmp_path, scale):
    """The boxes' edge must not depend on their labels' widths. The offscreen font measures "Name:" and
    "Tags:" alike, so the fence widens one label itself: the real fonts differ (snap ``sounds:naming``)."""
    host = _sheet_host(scale)
    d = make_doc(tmp_path)
    QVBoxLayout(host).addWidget(d)
    _label_for(d, d.tags_edit).setText("Tags, comma-separated:")
    host.resize(1100, 1600)
    host.show()
    d.select("sfx", 912)
    _pump(app)
    name_lbl, tags_lbl = _label_for(d, d.name_edit), _label_for(d, d.tags_edit)
    fm_n, fm_t = QFontMetricsF(name_lbl.font()), QFontMetricsF(tags_lbl.font())
    assert fm_n.horizontalAdvance(name_lbl.text()) != fm_t.horizontalAdvance(tags_lbl.text()), \
        "premise: two labels of different widths"
    left_n = d.name_edit.mapTo(host, QPoint(0, 0)).x()
    left_t = d.tags_edit.mapTo(host, QPoint(0, 0)).x()
    assert left_n == left_t, f"{scale}%: the Name box starts at x={left_n}, the Tags box at x={left_t}"
    assert d.name_edit.width() == d.tags_edit.width(), "the two boxes do not end on one edge either"
    for lbl, edit in ((name_lbl, d.name_edit), (tags_lbl, d.tags_edit)):
        assert lbl.buddy() is edit, "a label lost its box (its mnemonic and its screen-reader name)"
    d.shutdown()


# ============================================================================ A3: the ledgers show whole rows
_DEP_ROWS = 5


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


def _assert_whole_rows(lst, tag, rows=_DEP_ROWS):
    row_h = lst.sizeHintForRow(0)
    assert lst.count() > rows and row_h > 0, f"{tag}: premise -- more rows than the list shows"
    vp = lst.viewport().height()
    whole, cut = _rows_seen(lst)
    assert cut == 0, f"{tag}: a {vp}px viewport over {row_h}px rows cuts the last one ({whole} whole + a cut)"
    assert vp == rows * row_h, f"{tag}: the viewport is {vp}px, {rows} rows are {rows * row_h}px"


def _build_doc(app, host, monkeypatch, rows):
    monkeypatch.setattr(jobs, "scan_deployed_reverts", lambda *a, **k: rows)
    doc = BuildDoc(pick_palette("dark"), _REPO, run=lambda *a, **k: True, problems=lambda *a, **k: None)
    QVBoxLayout(host).addWidget(doc)
    host.resize(1100, 1800)
    host.show()
    doc._refresh_deployed()
    _pump(app)
    assert doc.dep_list.isVisible(), "premise: the ledger is on screen"
    return doc


def _ledger_rows(n, name="TESTROOM"):
    return [{"kind": "field", "id": str(4003 + i), "name": f"{name}{i}", "script": f"r{i}.py", "mtime": 1.0}
            for i in range(n)]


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


def _models_doc(app, host, tmp_path, monkeypatch, n):
    from ff9mapkit.models import deployed
    entries = [{"name": f"GEO_X{i}", "geo_id": 6000 + i} for i in range(n)]
    monkeypatch.setattr(deployed, "scan_mod", lambda mod: [dict(e) for e in entries])
    monkeypatch.setattr(deployed, "describe", lambda e: f"minted model — {e['name']} (id {e['geo_id']})")
    monkeypatch.setattr(deployed, "next_mint_id", lambda mod, floor: floor)
    doc = modelsdoc.ModelsDoc(pick_palette("dark"), ".", run=lambda *a, **k: True, model_thumbs=_StubModelThumbs())
    QVBoxLayout(host).addWidget(doc)
    host.resize(1400, 1800)
    host.show()
    mod = tmp_path / "mod"
    mod.mkdir(exist_ok=True)
    doc.mdl_mod.setText(str(mod))
    doc.on_deployed_refresh()
    _pump(app)
    assert doc.dep_list.count() == n
    return doc


@pytest.mark.parametrize("scale", (100, 125, 150))
def test_the_build_ledger_shows_whole_rows_at_every_text_size(app, monkeypatch, scale):
    host = _sheet_host(scale)
    doc = _build_doc(app, host, monkeypatch, _ledger_rows(7))
    _assert_whole_rows(doc.dep_list, f"Build {scale}%")


@pytest.mark.parametrize("scale", (100, 125, 150))
def test_the_models_ledger_shows_whole_rows_at_every_text_size(app, tmp_path, monkeypatch, scale):
    host = _sheet_host(scale)
    doc = _models_doc(app, host, tmp_path, monkeypatch, 7)
    _assert_whole_rows(doc.dep_list, f"Models {scale}%")


def test_both_ledgers_follow_a_live_text_size_change(app, tmp_path, monkeypatch):
    """The tabs are NOT rebuilt when the dial moves (the shell re-renders the sheet), so a height computed
    once would be the defect again, one change later."""
    b_host, m_host = _sheet_host(100), _sheet_host(100)
    bdoc = _build_doc(app, b_host, monkeypatch, _ledger_rows(7))
    mdoc = _models_doc(app, m_host, tmp_path, monkeypatch, 7)
    before = (bdoc.dep_list.height(), mdoc.dep_list.height())
    _dial(app, b_host, 150)
    _dial(app, m_host, 150)
    _assert_whole_rows(bdoc.dep_list, "Build 100 -> 150")
    _assert_whole_rows(mdoc.dep_list, "Models 100 -> 150")
    assert (bdoc.dep_list.height(), mdoc.dep_list.height()) != before, "neither ledger grew with the dial"


def test_an_empty_ledger_already_stands_at_the_height_it_fills_to(app, monkeypatch):
    host = _sheet_host(150)
    doc = _build_doc(app, host, monkeypatch, [])
    empty = doc.dep_list.height()
    monkeypatch.setattr(jobs, "scan_deployed_reverts", lambda *a, **k: _ledger_rows(7))
    doc._refresh_deployed()
    _pump(app)
    assert doc.dep_list.height() == empty, f"the ledger jumped {empty} -> {doc.dep_list.height()}px on its first fill"
    _assert_whole_rows(doc.dep_list, "Build 150% after a fill")


def test_a_row_wider_than_the_ledger_brings_its_scroll_bar_without_cutting_a_row(app, monkeypatch):
    """A row wider than the list brings the horizontal bar, and the bar takes its height out of the rows."""
    host = _sheet_host(150)
    doc = _build_doc(app, host, monkeypatch, _ledger_rows(7, name="W" * 300))
    assert doc.dep_list.horizontalScrollBar().isVisible(), "premise: the long row brought a scroll bar"
    _assert_whole_rows(doc.dep_list, "Build 150% under a scroll bar")


@pytest.mark.parametrize("laid_out", (False, True), ids=("bare", "in-a-layout"))
def test_a_ledger_built_under_a_styled_parent_stands_at_its_fill_height(app, laid_out):
    """``WholeRowList(rows, parent)``: built straight under a parent that already carries the sheet. A QFrame
    takes the sheet's frame only AFTER its Polish (QFrame::event), later than the StyleChange it heard at
    construction -- so a list fitted only then stood short by twice the frame's growth, and jumped on its
    first fill. Both ledgers today are built parentless and reparented by ``addWidget`` (a path that heard the
    sheet in time); this is the other way in."""
    host = _sheet_host(150)
    lst = widgets.WholeRowList(_DEP_ROWS, host)
    if laid_out:
        QVBoxLayout(host).addWidget(lst)
    host.resize(600, 800)
    host.show()
    _pump(app)
    empty = lst.height()
    assert empty == lst.fit_height(), \
        f"the empty list stands {empty}px tall, its own rows and frame measure {lst.fit_height()}px"
    lst.addItems([f"row {i}" for i in range(7)])
    _pump(app)
    assert lst.height() == empty, f"the list jumped {empty} -> {lst.height()}px on its first fill"
    _assert_whole_rows(lst, "a styled parent's list, 150%")


# ============================================================================ A4: the card cell holds its caption
#   Both card pickers: the field cards (A4: the room, then '#id') and the model cards (review: the GEO name,
#   then 'id NNN'). Each is (build the dialog on a host, the art's height).
_PICKERS = {
    "fields": (lambda host: fieldcards.FieldCardPicker(host, pick_palette("dark"), None), fieldcards.CARD_H),
    "models": (lambda host: modelcards.ModelCardPicker(host, pick_palette("dark"), None), modelcards.CARD_ICON),
}


def _picker(app, host, kind="fields"):
    dlg = _PICKERS[kind][0](host)
    dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dlg.show()
    _pump(app)
    return dlg


def _assert_card_fits(dlg, tag, art_h=fieldcards.CARD_H):
    """The cell IS what a card asks -- EQUAL, not merely enough: a px constant tall enough at one text size
    would pass an at-least check by luck (the field cell's old 170px did, offscreen at 100%)."""
    lw = dlg.listw
    assert lw.count(), f"{tag}: premise -- cards to measure"
    first = lw.model().index(0, 0)
    ask = lw.sizeHintForIndex(first)                  # what a card asks: art + caption + the sheet's padding
    grid = lw.gridSize()
    lines = 2 * QFontMetricsF(lw.font()).lineSpacing()   # the caption's two lines
    assert grid.height() == ask.height(), f"{tag}: a {grid.height()}px cell for a card that asks {ask.height()}px"
    assert lw.visualRect(first).height() >= ask.height(), \
        f"{tag}: the card is painted {lw.visualRect(first).height()}px tall of the {ask.height()}px it asks"
    assert grid.height() - art_h >= lines, \
        f"{tag}: {grid.height() - art_h}px under the art for two {lines / 2:.1f}px caption lines"


@pytest.mark.parametrize("kind", tuple(_PICKERS))
@pytest.mark.parametrize("scale", (100, 150))
def test_every_card_cell_holds_both_caption_lines(app, scale, kind):
    host = _sheet_host(scale)
    dlg = _picker(app, host, kind)
    try:
        _assert_card_fits(dlg, f"{kind} {scale}%", _PICKERS[kind][1])
    finally:
        dlg.reject()


@pytest.mark.parametrize("kind", tuple(_PICKERS))
def test_the_card_cell_follows_a_live_text_size_change(app, kind):
    host = _sheet_host(100)
    dlg = _picker(app, host, kind)
    try:
        before = dlg.listw.gridSize().height()
        _dial(app, host, 150)
        _assert_card_fits(dlg, f"{kind} 100 -> 150", _PICKERS[kind][1])
        assert dlg.listw.gridSize().height() > before, "the cell did not grow with the caption"
    finally:
        dlg.reject()


# ============================================================================ review: one probe, every site
def test_one_probe_measures_the_ledger_row_and_both_card_cells(app, monkeypatch):
    """THE CALL-SITE LAW for the review's de-duplication: the ledger's row and both card cells are measured
    by ``widgets.probe_item_size`` -- one 'what does one item ask' probe, not a copy per site that can drift.
    Each site is asked for its measure with the probe recording who called it."""
    seen = []
    real = widgets.probe_item_size

    def spy(view, text, **kw):
        seen.append(view)
        return real(view, text, **kw)

    monkeypatch.setattr(widgets, "probe_item_size", spy)
    host = _sheet_host(100)
    lst = widgets.WholeRowList(_DEP_ROWS)
    QVBoxLayout(host).addWidget(lst)
    fdlg, mdlg = _picker(app, host, "fields"), _picker(app, host, "models")
    try:
        for site, measure in (("WholeRowList.row_height", lst.row_height),
                              ("FieldCardPicker._card_ask", fdlg._card_ask),
                              ("ModelCardPicker._card_ask", mdlg._card_ask)):
            seen.clear()
            measure()
            assert seen, f"{site} measured its item without widgets.probe_item_size"
    finally:
        fdlg.reject()
        mdlg.reject()

"""Small-dialog fences, batch 7 (GUI audit): Setup & Health, the animation picker, the disclosure drawer, the
field card picker, the Ctrl-K command palette and Save as prefab.

* D1 -- the Setup & Health console was a fixed 180px that could not give height back, so on a short screen the
  dialog squeezed its HEALTH REPORT instead and the Memoria engine advice was clipped; a re-check never re-fitted
  it. The console now has a floor in lines of its own font and opens at its room lines; the report keeps its full
  height when the room allows and scrolls when it does not, showing WHOLE rows only with the first row of its
  worst level in view; a report over its room by its own padding alone shows no scroll bar; every refresh
  re-fits, and neither a Re-check nor a reopen undoes the user's own size; the room is fit_dialog's own share.
* D2 -- Close offered to kill the engine install partway, which can leave a mix of old and new engine DLLs. It now
  refuses during that step and says why in words true for the whole step; the engine button runs the engine step
  alone (``--no-extract``), so a first run's template extraction is never held behind the refusal; the ordinary
  setup step still offers the stop.
* D3 -- the animation picker had no default button, so Enter played the clip (gesture) or opened the stand slot's
  Browse (slots). Enter is Use this now, from the list (which answers Enter itself) and from a slot's box, and on
  a focused transport button; any other focused button answers Enter with its own action (Cancel cancels, Auto
  clears its slot).
* D4 -- ``anim.animate_height`` never stopped the animation already running. With motion ON that claim does not
  reproduce (Qt stops a running QPropertyAnimation on the same property when the next starts: a premise pin
  below); the motion-OFF path starts no animation, so a collapse begun with motion on finished after the
  instant expand and hid the body of a drawer that reads open. Both paths stop it now, and the undo grows from
  where the body stands.
* D5 -- the field card picker: Enter in the search box with several matches did nothing. A refill highlights the
  first card (unless the user chose one) and the count line names it; Enter (or Down) in the search box and Enter
  in the region list move to the cards; Enter there picks.
* D6 -- the Ctrl-K palette filtered on the label and kind but not the CATEGORY it shows, missed the Undo, Redo and
  Find shortcut hints, and showed an empty list for no match.
* D7 -- Save as prefab named the prefab once, at open; the name now follows the ticked steps until the user edits
  the name box (emptying it included).

Offscreen: the D1 fences compare a layout with ITSELF (the report's height for the width it is given, the console's
floor from its own font), never a px constant, so the offscreen font DB cannot make them lie; the pixels are the
``dlg:setup`` / ``dlg:setup-short`` snaps at --scale 150. Nothing here reads the developer's machine: every install
lookup answers "no game" (``_no_real_install``), the health report is a fixture, the prefs store is the root
conftest's pin plus ``prefs._path`` below, the only process started is a sleeping Python child that is killed, and
every message box is the module-level stub below (a static box would exec a real modal and hang the run).
"""
from __future__ import annotations

import math
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QAbstractAnimation, QEvent, QObject, QPoint, QProcess, Qt, Signal   # noqa: E402
from PySide6.QtGui import QFontMetricsF, QKeySequence, QShortcut           # noqa: E402
from PySide6.QtTest import QTest                                            # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton             # noqa: E402

from ff9mapkit import blockmodel, config, health, prefs                     # noqa: E402
from ff9mapkit.editor.theme import pick_palette                             # noqa: E402
from ff9mapkit.workspace import anim, setupdialog                           # noqa: E402

_QWIDGETSIZE_MAX = (1 << 24) - 1


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup answers "no game", as on a machine without FF9 (the shape of
    tests/test_worldforest.py's pin)."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])


@pytest.fixture(autouse=True)
def _no_motion_leak():
    yield
    anim.set_enabled(False)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die HERE, not in a forced GC pass (THE GC-CHILD LAW's teardown half). Measured without it: a Setup &
    Health dialog held in a cycle through PySide's per-object signal cache was freed by a cyclic GC pass that ran
    inside the NEXT test's dialog construction, and the process died with a heap corruption (0xc0000374)."""
    yield
    qt_drain()


@pytest.fixture
def pal():
    return pick_palette("dark")


def _pump(app, n=6):
    for _ in range(n):
        app.processEvents()


# ============================================================================ D1/D2: Setup & Health
_ADVICE = ("novel fields run on stock Memoria; FORKED fields need the custom engine bundle -- install Memoria "
           "first, then Install engine patches, which backs up the live DLLs before it copies anything")


class _Boxes:
    """The setup dialog's MODULE NAME ``QMessageBox`` replaced by a recorder (never a Qt class patched): a static
    box execs a real modal, which hangs an offscreen run -- including the run against the unfixed code that proves
    a fence has teeth. ``question`` answers ``answer``."""

    class StandardButton:
        Yes, No, Ok = "Yes", "No", "Ok"

    def __init__(self):
        self.calls, self.answer = [], "No"

    def question(self, _parent, title, text, *a, **k):
        self.calls.append(("question", title, text))
        return self.answer

    def information(self, _parent, title, text, *a, **k):
        self.calls.append(("information", title, text))
        return "Ok"

    warning = information


@pytest.fixture
def boxes(monkeypatch):
    b = _Boxes()
    monkeypatch.setattr(setupdialog, "QMessageBox", b)
    return b


@pytest.fixture
def report(monkeypatch):
    """The health report the dialog renders: ``rows[0]`` rows, each with long advice (the Memoria row's shape)."""
    rows = [10]
    monkeypatch.setattr(health, "health_report", lambda *a, **k: [
        {"label": f"Check {i}", "value": "not detected", "level": "warn", "advice": _ADVICE}
        for i in range(rows[0])])
    return rows


def _room(monkeypatch, px):
    # raising=False: against the unfixed dialog (no seam) the pin is inert and the fence fails on the height
    monkeypatch.setattr(setupdialog.SetupHealthDialog, "_room_height", lambda self: px, raising=False)


def _setup(tmp_path, app):
    dlg = setupdialog.SetupHealthDialog(None, pick_palette("dark"), kit_cwd=tmp_path)
    dlg.show()
    _pump(app)
    return dlg


def _report_reachable(dlg):
    """Every row of the report can be READ: the area shows the whole report at its width, or scrolls exactly
    the part it cannot show. And no row's text is squeezed below the height its wrapped words need."""
    host = dlg.grid_host
    full = host.heightForWidth(host.width())
    vp = dlg.report.viewport().height()
    assert host.height() >= full, f"the report is squeezed below its own text: {host.height()} < {full}"
    bar = dlg.report.verticalScrollBar()
    assert vp + bar.maximum() >= full, f"rows past the scroll range cannot be reached: {vp}+{bar.maximum()} < {full}"
    for lab in host.findChildren(QLabel):
        if lab.wordWrap():
            assert lab.height() >= lab.heightForWidth(lab.width()), f"clipped: {lab.text()[:40]!r}"


def test_the_console_has_a_floor_in_lines_of_its_own_font_and_gives_height_back(app, tmp_path, monkeypatch,
                                                                                  report, boxes):
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        c = dlg.console
        fm = QFontMetricsF(c.font())
        floor = math.ceil(fm.lineSpacing() * setupdialog.CONSOLE_LINES + 2 * c.document().documentMargin()
                          + 2 * c.frameWidth())
        assert c.minimumHeight() == floor, "the console's floor is lines of ITS OWN font, not a px constant"
        assert c.maximumHeight() == _QWIDGETSIZE_MAX, "the console can grow (it was setFixedHeight(180))"
        lay = dlg.layout()
        assert lay.stretch(lay.indexOf(c)) == 1, "the console takes the spare height"
        assert lay.stretch(lay.indexOf(dlg.report)) == 0, "the report keeps its own height, no more"
        assert c.height() >= floor
        _report_reachable(dlg)
        assert dlg.report.verticalScrollBar().maximum() == 0, "with room to spare the whole report shows"
    finally:
        dlg.close()


def test_a_short_room_scrolls_the_report_and_never_clips_it(app, tmp_path, monkeypatch, report, boxes):
    """The audit's trigger: a 1920x1080 screen at 150% -- less room than the report and a 180px console. The
    dialog fits the room, the console stands at its floor, and the report SCROLLS: no row is clipped."""
    room = 420
    _room(monkeypatch, room)
    dlg = _setup(tmp_path, app)
    try:
        assert dlg.height() <= room, f"the dialog overflows its room: {dlg.height()} > {room}"
        c = dlg.console
        assert c.viewport().height() >= QFontMetricsF(c.font()).lineSpacing() * setupdialog.CONSOLE_LINES, (
            "the console's floor shows CONSOLE_LINES lines of its own font")
        assert dlg.report.verticalScrollBar().maximum() > 0, "premise: this report does not fit the room"
        _report_reachable(dlg)
        assert _cut_rows(dlg) == []
    finally:
        dlg.close()


def _row_spans(dlg):
    """Each report row's ``(top, bottom)`` in the report VIEWPORT's coordinates. A row's value label spans its
    grid cell (a QLabel fills it), so its geometry IS the row's."""
    vp = dlg.report.viewport()
    out = []
    for lab in dlg._grid.findChildren(QLabel):
        if lab.wordWrap():                             # (the value cells; creation order = row order)
            top = lab.mapTo(vp, QPoint(0, 0)).y()
            out.append((top, top + lab.height()))
    return out


def _cut_rows(dlg):
    """The rows the viewport shows only PART of: cut at its top or bottom edge (clipped text, to a reader)."""
    h = dlg.report.viewport().height()
    return [(i, t, b) for i, (t, b) in enumerate(_row_spans(dlg)) if t < h and b > 0 and (t < 0 or b > h)]


def _need(app, tmp_path, monkeypatch):
    """``(rest, want, dialog)`` from a dialog with ample room: the height of everything but the report (the console
    at its floor), the report's whole height, and that (closed) dialog. A short room is then pinned RELATIVE to
    these, so the fences hold on any font (offscreen's stub DB included)."""
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        assert dlg.report.verticalScrollBar().maximum() == 0, "premise: the ample room holds the whole report"
        extra = dlg.console.height() - dlg.console.minimumHeight()
        return dlg.height() - dlg.report.height() - extra, dlg.report.height(), dlg
    finally:
        dlg.close()


@pytest.mark.parametrize("short", (20, 45, 70, 95, 120))
def test_a_scrolling_report_shows_whole_rows_never_a_cut_one(app, tmp_path, monkeypatch, report, boxes, short):
    """The review's finding at the audit's own room (1920x1080 at 150%): the Memoria advice's second line was cut at
    the viewport's edge -- reachable by scrolling, but on screen it read as clipped text. A report that scrolls
    shows WHOLE rows only; the next row starts below the edge, behind the scroll bar."""
    rest, want, _d = _need(app, tmp_path, monkeypatch)
    _room(monkeypatch, rest + want - short)
    dlg = _setup(tmp_path, app)
    try:
        assert dlg.report.verticalScrollBar().maximum() > 0, "premise: this room cannot hold the report"
        assert _cut_rows(dlg) == [], f"rows cut at the viewport's edge: {_cut_rows(dlg)}"
        assert dlg.height() <= rest + want - short, "and the dialog still fits its room"
        _report_reachable(dlg)
    finally:
        dlg.close()


def test_the_worst_row_is_in_view_when_the_report_scrolls(app, tmp_path, monkeypatch, boxes):
    """The rows the intro says to fix first are the ones a short room must not hide: when the first row of the
    report's worst level does not fit under the rows above it, the report opens scrolled to it, whole."""
    rows = [{"label": f"Check {i}", "value": "fine", "level": "ok", "advice": ""} for i in range(10)]
    rows[7] = {"label": "Memoria engine", "value": "not detected", "level": "bad", "advice": _ADVICE}
    monkeypatch.setattr(health, "health_report", lambda *a, **k: [dict(r) for r in rows])
    rest, _want, done = _need(app, tmp_path, monkeypatch)
    worst_end = _row_spans(done)[7][1]               # (scrolled to 0 at ample room: viewport = host coords)
    frame = 2 * done.report.frameWidth()
    _room(monkeypatch, rest + frame + worst_end - 8)  # the rows above it, and all but 8px of it
    dlg = _setup(tmp_path, app)
    try:
        assert dlg.report.verticalScrollBar().maximum() > 0, "premise: this room cannot hold the report"
        top, bottom = _row_spans(dlg)[7]
        assert 0 <= top and bottom <= dlg.report.viewport().height(), (
            f"the bad row is not whole in view: {top}..{bottom} in {dlg.report.viewport().height()}")
        assert dlg.report.verticalScrollBar().value() > 0, "(from the top, the bad row would not fit: it scrolled)"
        assert _cut_rows(dlg) == []
    finally:
        dlg.close()


def test_an_overflow_of_the_reports_padding_alone_shows_no_scroll_bar(app, tmp_path, monkeypatch, report, boxes):
    """Measured at 125%: the report was 3px taller than its room -- the grid's own bottom padding -- and showed a
    scroll bar with nothing behind it. A report that does not fit gives up that padding first."""
    rest, want, _d = _need(app, tmp_path, monkeypatch)
    _room(monkeypatch, rest + want - 2)
    dlg = _setup(tmp_path, app)
    try:
        assert dlg.report.verticalScrollBar().maximum() == 0, "a scroll bar for 2px of padding"
        h = dlg.report.viewport().height()
        assert all(0 <= t and b <= h for t, b in _row_spans(dlg)), "every row shows, whole"
    finally:
        dlg.close()


def test_the_console_opens_at_its_room_lines_when_the_screen_has_them(app, tmp_path, monkeypatch, report, boxes):
    """With room to spare the console opens CONSOLE_ROOM_LINES lines of its OWN font tall (plus its own chrome),
    the old 180px at 100% text -- not Qt's constant text-box hint with the spare lines piled on top."""
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        c = dlg.console
        ls = QFontMetricsF(c.font()).lineSpacing()
        chrome = 2 * c.document().documentMargin() + 2 * c.frameWidth()
        assert abs(c.height() - (ls * setupdialog.CONSOLE_ROOM_LINES + chrome)) <= 2, (
            f"{c.height()}px is {(c.height() - chrome) / ls:.1f} lines, not {setupdialog.CONSOLE_ROOM_LINES}")
    finally:
        dlg.close()


def test_a_reopen_keeps_the_size_the_user_gave_the_dialog(app, tmp_path, monkeypatch, report, boxes):
    """The shell reuses ONE dialog and refreshes it, hidden, before each open: that refresh re-measures the report
    but must not throw away the size the user dragged the dialog to (a Re-check never did)."""
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        dlg.resize(dlg.width() + 240, dlg.height() + 160)
        _pump(app)
        mine = dlg.size()
        dlg.close()
        _pump(app)
        dlg.refresh()                                  # the shell's order: refresh while hidden, then open
        dlg.show()
        _pump(app)
        assert dlg.width() >= mine.width() and dlg.height() >= mine.height(), (
            f"the reopen forgot the user's size: {dlg.size().toTuple()} < {mine.toTuple()}")
    finally:
        dlg.close()


def test_the_room_is_fit_dialogs_own_share_of_the_screen(app, tmp_path, monkeypatch, report, boxes):
    """One number: the room the dialog measures its report against, and the clamp fit_dialog sizes every modal
    by, are the same share of the screen -- change it in widgets and both follow."""
    from ff9mapkit.workspace import widgets
    report[0] = 40                                     # (a report taller than half of any screen)
    dlg = setupdialog.SetupHealthDialog(None, pick_palette("dark"), kit_cwd=tmp_path)
    try:
        screen = dlg.screen() or QApplication.primaryScreen()
        avail = screen.availableGeometry().height()
        for share in (0.85, 0.5):
            monkeypatch.setattr(widgets, "MODAL_HEIGHT_SHARE", share)
            assert dlg._room_height() == int(avail * share), f"the setup dialog's room ignores the share {share}"
            widgets.fit_dialog(dlg, ch=114)
            assert dlg.height() <= int(avail * share), f"fit_dialog's clamp ignores the share {share}"
    finally:
        dlg.close()


def test_a_refresh_refits_the_dialog_to_the_new_report(app, tmp_path, monkeypatch, report, boxes):
    """Re-check (and every reopen: the shell keeps one instance) re-measures the report. A report that GROWS
    while the dialog is open gets its full height when the room allows -- it is not scrolled inside the old
    report's height."""
    _room(monkeypatch, 3000)
    report[0] = 2
    dlg = _setup(tmp_path, app)
    try:
        report[0] = 12
        dlg.refresh()
        _pump(app)
        _report_reachable(dlg)
        assert dlg.report.verticalScrollBar().maximum() == 0, "the re-fitted report shows every row"
        assert dlg.report.viewport().height() >= dlg.grid_host.heightForWidth(dlg.grid_host.width())
    finally:
        dlg.close()


def _sleeper(*extra):
    return [sys.executable, "-c", "import time; time.sleep(30)", *extra]


def _stop(dlg):
    if dlg.proc is not None and dlg.proc.state() != QProcess.ProcessState.NotRunning:
        dlg.proc.kill()
        dlg.proc.waitForFinished(3000)


def test_close_during_the_engine_install_refuses_and_says_why(app, tmp_path, monkeypatch, report, boxes):
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        dlg._run(_sleeper("--install-engine", str(tmp_path / "bundle.zip")), "Engine install")
        assert dlg.proc.waitForStarted(10000), "premise: the stand-in step is running"
        assert dlg.close() is False, "Close stopped the engine install partway"
        assert dlg.isVisible() and dlg._busy(), "the install must run on, in a dialog that stays open"
        assert not any(c[0] == "question" for c in boxes.calls), "an engine install is never offered a stop"
        told = [c for c in boxes.calls if c[0] == "information"]
        assert len(told) == 1 and "DLL" in told[0][2] and "partway" in told[0][2], told
        assert "still running" in told[0][2] and "right now" not in told[0][2], (
            "the refusal says the INSTALL is running, true in every phase of it -- not that DLLs are being "
            "copied right now (the path check and the Memoria probe run first)")
        dlg.reject()                                   # Esc routes through the same guard
        assert dlg.isVisible() and dlg._busy()
    finally:
        _stop(dlg)
        _pump(app)
        dlg.close()


def test_close_during_ordinary_setup_still_offers_the_stop(app, tmp_path, monkeypatch, report, boxes):
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        dlg._run(_sleeper(), "Setup")
        assert dlg.proc.waitForStarted(10000)
        boxes.answer = "No"
        assert dlg.close() is False and dlg._busy(), "No keeps the dialog open"
        boxes.answer = "Yes"
        assert dlg.close() is True, "Yes stops the setup step and closes"
        assert not dlg._busy()
        assert [c[0] for c in boxes.calls] == ["question", "question"]
    finally:
        _stop(dlg)
        dlg.close()


def test_the_engine_button_runs_the_engine_step_and_nothing_else(app, tmp_path, monkeypatch, report, boxes):
    """The guard keys on the ARGV's ``--install-engine``, and the one button that installs the engine puts it
    there -- with ``--no-extract``: ``setup`` extracts the templates FIRST when they are missing (1-2 minutes,
    safe to stop), so without it a first run's whole extraction sat behind the no-stop refusal. The CLI's own
    parser reads the argv back, so the flag is one ``setup`` knows."""
    _room(monkeypatch, 3000)
    dlg = _setup(tmp_path, app)
    try:
        class _Files:
            @staticmethod
            def getOpenFileName(*_a, **_k):
                return str(tmp_path / "bundle.zip"), ""
        monkeypatch.setattr(setupdialog, "QFileDialog", _Files)
        boxes.answer = "Yes"
        ran = []
        monkeypatch.setattr(dlg, "_run", lambda argv, headline: ran.append(list(argv)))
        dlg.on_engine()
        assert ran and "--install-engine" in ran[0]
        from ff9mapkit import cli
        assert ran[0][1:3] == ["-m", "ff9mapkit"]
        ns = cli.build_parser().parse_args([str(a) for a in ran[0][3:]])
        assert ns.install_engine == str(tmp_path / "bundle.zip")
        assert ns.no_extract, "the engine button also ran the template extraction, behind the no-stop guard"
    finally:
        dlg.close()


# ============================================================================ D3: the animation picker's Enter
class _StubAnimFrames(QObject):
    """The frame service's surface with no worker and no install reach (test_anim_picker's double). Every clip is
    WARM: two frames on disk under the test's tmp dir, so an armed clip has a live, enabled Play button -- the
    button the dialog's accidental default used to be."""

    clipPlanned = Signal(str, int, int)
    frameReady = Signal(str, int, int, str)
    clipDone = Signal(str, int)
    clipMissed = Signal(str, int, str)

    def __init__(self, png):
        super().__init__()
        self.png = png

    def cached_frame(self, geo, anim_id, frame):
        return self.png

    def cached_meta(self, geo, anim_id):
        return None

    def missed_reason(self, geo, anim_id):
        return None

    def request_clip(self, geo, anim_id):
        return {"rendered_frames": [0, 1], "fps": 30}

    def supersede(self):
        pass

    def invalidate(self):
        pass

    def hold(self):
        pass

    def release(self):
        pass


@pytest.fixture
def picker(app, tmp_path, monkeypatch):
    """An animation picker with PREVIEWS ON (the transport shows, as on a machine with the game) over the warm
    stub above -- nothing reaches an install or a cache."""
    from PySide6.QtGui import QPixmap
    from ff9mapkit.workspace.animpicker import AnimPickerDialog
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")
    png = tmp_path / "frame.png"
    pm = QPixmap(8, 8)
    pm.fill(Qt.GlobalColor.white)
    pm.save(str(png), "PNG")
    made = []

    def _make(mode):
        block = blockmodel.resolve_block_model({"model": "GEO_MAIN_F0_VIV"}, kind="npc", strict=False)
        dlg = AnimPickerDialog(None, pick_palette("dark"), mode=mode, block=block, current="",
                               anim_frames=_StubAnimFrames(str(png)))
        made.append(dlg)
        dlg.show()
        _pump(app)
        return dlg

    yield _make
    for dlg in made:
        dlg.close()
        dlg.deleteLater()


def test_enter_on_a_highlighted_clip_uses_it_and_never_plays_it(app, picker):
    dlg = picker("gesture")
    assert dlg.listw.count() > 1, "premise: the rig has clips"
    dlg.listw.setCurrentRow(1)
    _pump(app)
    assert dlg.anim_play.isVisible() and dlg.anim_play.isEnabled(), "premise: a warm clip has a live Play"
    dlg.listw.setFocus()
    want = dlg._row_value(dlg.listw.item(1).data(Qt.ItemDataRole.UserRole))
    QTest.keyClick(dlg.listw, Qt.Key.Key_Return)
    _pump(app)
    assert not dlg.anim_play.isChecked(), "Enter toggled Play (the dialog's accidental default)"
    assert dlg.result == want, "Enter on a highlighted clip is Use this"
    assert dlg.isHidden(), "and the dialog answered"


def test_use_this_is_the_default_and_the_transport_never_claims_enter(app, picker):
    """Use this is the named default (Enter in the list or a slot's box). The transport's buttons are preview
    controls -- a click on Play focuses it -- so they never take Enter on focus; every other button keeps
    answering Enter with its own action (Cancel cancels, Auto clears: the fences below)."""
    from ff9mapkit.workspace.animpicker import AnimPickerDialog
    for mode in ("gesture", "slots"):
        dlg = picker(mode)
        assert dlg.use_btn.isDefault(), f"{mode}: Use this is the dialog's default"
        transport = [getattr(dlg, n) for n in AnimPickerDialog._TRANSPORT if getattr(dlg, n, None) is not None]
        assert (mode == "slots") or len(transport) == 3, "premise: gesture mode has the transport"
        assert not [b.accessibleName() for b in transport if b.autoDefault()], f"{mode}: the transport claims Enter"
        own = [b for b in dlg.findChildren(QPushButton) if b is not dlg.use_btn and b not in transport]
        assert own and all(b.autoDefault() for b in own), (
            f"{mode}: these lost their own Enter: {[b.text() for b in own if not b.autoDefault()]}")


def _button(dlg, text=None, name=None):
    return next(b for b in dlg.findChildren(QPushButton) if (text and b.text() == text)
                or (name and b.accessibleName() == name))


@pytest.mark.parametrize("mode", ("gesture", "slots"))
def test_enter_on_a_focused_cancel_cancels_and_writes_nothing(app, picker, mode):
    """The review's finding: with autoDefault stripped from every button, Enter on a focused Cancel fell through
    to the default and WROTE the highlighted clip (or the slot line) into the form."""
    dlg = picker(mode)
    if mode == "gesture":
        dlg.listw.setCurrentRow(1)
    else:
        dlg.slot_edits["walk"].setText("200")
    _pump(app)
    cancel = _button(dlg, text="Cancel")
    cancel.setFocus()
    QTest.keyClick(cancel, Qt.Key.Key_Return)
    _pump(app)
    assert dlg.result is None, f"Enter on Cancel answered {dlg.result!r}"
    assert dlg.isHidden(), "and Cancel closed the dialog"


def test_enter_on_a_focused_auto_clears_its_slot_and_answers_nothing(app, picker):
    dlg = picker("slots")
    stand = dlg.slot_edits["stand"]
    stand.setText("148")
    auto = _button(dlg, name="Clear the stand slot back to auto")
    auto.setFocus()
    QTest.keyClick(auto, Qt.Key.Key_Return)
    _pump(app)
    assert stand.text() == "", "Enter on Auto did not clear its slot"
    assert dlg.result is None and dlg.isVisible(), f"Enter on Auto answered the dialog: {dlg.result!r}"


class _EatReturn(QObject):
    """Closes the DEFAULT-BUTTON path: the dialog never sees Return. Whatever answers Enter then, answered it
    itself -- the only way to tell a list wired to ``itemActivated`` from one wired to ``itemDoubleClicked``
    (with the default path open, Enter on a row reaches Use this either way)."""

    def eventFilter(self, _obj, ev):                   # noqa: N802 (Qt override)
        return ev.type() == QEvent.Type.KeyPress and ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)


def test_the_clip_list_answers_enter_itself(app, picker):
    dlg = picker("gesture")
    eat = _EatReturn(dlg)
    dlg.installEventFilter(eat)
    dlg.listw.setCurrentRow(1)
    _pump(app)
    want = dlg._row_value(dlg.listw.item(1).data(Qt.ItemDataRole.UserRole))
    QTest.keyClick(dlg.listw, Qt.Key.Key_Return)
    _pump(app)
    assert dlg.result == want, "Enter on a row only answered through the default button"


def test_enter_on_the_focused_play_button_is_use_this_and_space_still_plays(app, picker):
    dlg = picker("gesture")
    dlg.listw.setCurrentRow(0)
    _pump(app)
    dlg.anim_play.setFocus()
    QTest.keyClick(dlg.anim_play, Qt.Key.Key_Space)
    assert dlg.anim_play.isChecked(), "Space presses the focused button"
    QTest.keyClick(dlg.anim_play, Qt.Key.Key_Return)
    _pump(app)
    # (closing disarms the player, so Play's own state after the answer says nothing either way)
    assert dlg.result is not None and dlg.isHidden(), "Enter on a focused Play is Use this, not a toggle"


def test_enter_in_a_slot_box_uses_the_line_and_never_opens_a_browse(app, picker, monkeypatch):
    dlg = picker("slots")
    browsed = []
    monkeypatch.setattr(dlg, "_browse_slot", lambda slot: browsed.append(slot))   # (a real one would exec)
    stand = dlg.slot_edits["stand"]
    stand.setFocus()
    QTest.keyClicks(stand, "148")
    QTest.keyClick(stand, Qt.Key.Key_Return)
    _pump(app)
    assert browsed == [], "Enter in a slot box opened that slot's Browse (a second picker)"
    assert dlg.result is not None and "148" in dlg.result, "Enter is Use this: the line is answered"


# ============================================================================ D4: a collapse undone mid-way
def _finish_running(widget):
    """Run every height animation still RUNNING on ``widget`` to its end, oldest first -- what 160ms of real time
    does, deterministically (the collapse was started first, so it lands first)."""
    for a in widget.findChildren(QAbstractAnimation):
        if a.state() == QAbstractAnimation.State.Running:
            a.setCurrentTime(a.duration())


def test_premise_qt_stops_a_running_height_animation_when_the_next_one_starts(app):
    """PREMISE PIN (passes with or without the D4 fix -- the audit row's main claim does not reproduce): with
    motion ON, a QPropertyAnimation started on the same (object, property) STOPS the one still running
    (QPropertyAnimation::updateState), and a stopped animation emits no ``finished``. So a collapse undone
    mid-way already ended open. The defect that does reproduce is the motion-OFF path below, which starts no
    animation and so stops nothing."""
    from ff9mapkit.workspace.widgets import disclosure
    anim.set_enabled(True)
    box = disclosure("Advanced", expanded=True)
    box.content_layout.addWidget(QLabel("a row of advanced options"))
    body = box.content_layout.parentWidget()
    box.show()
    _pump(app)
    try:
        box.toggle_button.setChecked(False)            # collapse: 160ms to go...
        box.toggle_button.setChecked(True)             # ...and undone at once
        _finish_running(body)
        _pump(app)
        assert box.toggle_button.isChecked()
        assert body.isVisible(), "the stale collapse finished last and hid the body of an open drawer"
        assert body.maximumHeight() == _QWIDGETSIZE_MAX, "the expand released its pin"
    finally:
        anim.set_enabled(False)
        box.close()


def test_an_expand_that_undoes_a_collapse_grows_from_where_the_body_stands(app):
    """The undo grows from the body's current height, never a flash to 0 first."""
    from ff9mapkit.workspace.widgets import disclosure
    anim.set_enabled(True)
    box = disclosure("Advanced", expanded=True)
    box.content_layout.addWidget(QLabel("a row of advanced options"))
    body = box.content_layout.parentWidget()
    box.show()
    _pump(app)
    try:
        box.toggle_button.setChecked(False)
        standing = body.height()
        assert standing > 0, "premise: the collapse has not run yet"
        box.toggle_button.setChecked(True)
        running = [a for a in body.findChildren(QAbstractAnimation)
                   if a.state() == QAbstractAnimation.State.Running]
        assert len(running) == 1, "one transition at a time"
        assert running[0].startValue() == standing, "the expand jumped to 0 before growing"
    finally:
        anim.set_enabled(False)
        box.close()


def test_turning_motion_off_mid_animation_cannot_hide_an_open_drawer(app):
    """The synchronous (motion off) path stops a transition started while motion was on, too."""
    from ff9mapkit.workspace.widgets import disclosure
    anim.set_enabled(True)
    box = disclosure("Advanced", expanded=True)
    box.content_layout.addWidget(QLabel("a row"))
    body = box.content_layout.parentWidget()
    box.show()
    _pump(app)
    try:
        box.toggle_button.setChecked(False)
        anim.set_enabled(False)
        box.toggle_button.setChecked(True)
        _finish_running(body)
        _pump(app)
        assert body.isVisible() and body.maximumHeight() == _QWIDGETSIZE_MAX
    finally:
        box.close()


# ============================================================================ D5: the field card picker's Enter
class _StubFieldThumbs(QObject):
    ready = Signal(str, str)
    missed = Signal(str)

    def cached(self, member):
        return None

    def request(self, member, project_toml, real_id):
        return None

    def request_many(self, jobs):
        return 0

    def bulk_pending(self):
        return 0

    def cancel_bulk(self):
        return 0


def _cards(app, initial=""):
    from ff9mapkit.workspace.fieldcards import FieldCardPicker
    dlg = FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs(), initial=initial)
    dlg.show()
    _pump(app)
    return dlg


def test_enter_with_several_matches_moves_to_the_cards_and_enter_there_picks(app):
    dlg = _cards(app)
    dlg.q.setFocus()
    QTest.keyClicks(dlg.q, "cargo")
    _pump(app)
    assert dlg.listw.count() > 1, "premise: several matches"
    assert dlg.listw.currentRow() == 0, "a refill highlights the first card"
    first = str(dlg.listw.item(0).data(Qt.ItemDataRole.UserRole))
    QTest.keyClick(dlg.q, Qt.Key.Key_Return)
    _pump(app)
    assert dlg.result is None and dlg.isVisible(), "Enter among several matches must not pick blind"
    assert dlg.focusWidget() is dlg.listw, "Enter moves to the cards"
    QTest.keyClick(dlg.listw, Qt.Key.Key_Return)
    assert dlg.result == first, "Enter on a card picks it"


def test_down_in_the_search_box_moves_to_the_cards(app):
    dlg = _cards(app)
    try:
        dlg.q.setFocus()
        QTest.keyClicks(dlg.q, "cargo")
        QTest.keyClick(dlg.q, Qt.Key.Key_Down)
        _pump(app)
        assert dlg.focusWidget() is dlg.listw and dlg.listw.currentRow() == 0
        assert dlg.result is None
    finally:
        dlg.reject()


def test_a_highlighted_forked_card_still_says_why_place_is_lit(app):
    """The refill's highlight lights Place on a room the project forks; the count line the refill writes must
    keep the reason (``_describe`` wrote it, and the count overwrote it)."""
    from ff9mapkit.workspace import fieldcards
    first = fieldcards.field_entries()[0].id
    dlg = fieldcards.FieldCardPicker(None, pick_palette("dark"), _StubFieldThumbs(), place_members={first: "MYFORK"})
    try:
        assert dlg.listw.currentRow() == 0
        assert dlg.place_btn.isEnabled() and "MYFORK" in dlg.info.text(), dlg.info.text()
        assert "fields" in dlg.info.text(), "the count still leads the line"
    finally:
        dlg.reject()


def test_enter_in_the_region_list_moves_to_the_cards_and_never_picks(app):
    """The review's finding: with a card always highlighted, Enter in the REGION list fell through to Use this and
    picked a card nobody chose (and the card picker's caller writes it into the form). Enter there moves to the
    cards, as it does from the search box."""
    dlg = _cards(app)
    try:
        dlg.regions.setFocus()
        dlg.regions.setCurrentRow(1)                   # a region of several fields
        _pump(app)
        assert dlg.listw.count() > 1, "premise: several cards"
        QTest.keyClick(dlg.regions, Qt.Key.Key_Return)
        _pump(app)
        assert dlg.result is None and dlg.isVisible(), f"Enter on a region picked a card: {dlg.result!r}"
        assert dlg.focusWidget() is dlg.listw, "Enter on a region moves to its cards"
    finally:
        dlg.reject()


def test_a_refill_keeps_only_a_card_the_user_chose(app):
    """The review's finding: a refill's own highlight was kept by the next refill as if chosen, so broadening a
    query left a NON-first card lit, and Enter, Enter picked it. Only a card the user moved to survives a refill;
    otherwise the first card is the highlight."""
    from ff9mapkit.workspace import fieldcards
    es = fieldcards.field_entries()

    def ids(q):
        return [e.id for e in es if q in e.name.lower() or q in e.summary.lower() or q == str(e.id)]
    narrow, broad = "vista/meeting", "a"
    assert ids(narrow) and ids(narrow)[0] in ids(broad) and ids(narrow)[0] != ids(broad)[0], "premise"
    dlg = _cards(app)
    try:
        dlg.q.setText(narrow)
        dlg.q.setText(broad)
        assert dlg.listw.currentRow() == 0, "a refill kept its own earlier highlight as if it were chosen"
        dlg.listw.setCurrentRow(2)                     # the USER moves to a card...
        chosen = dlg.listw.currentItem().data(Qt.ItemDataRole.UserRole)
        dlg.q.setText(broad + " ")
        dlg.q.setText(broad)                           # ...which survives the refills it is still in
        assert dlg.listw.currentItem().data(Qt.ItemDataRole.UserRole) == chosen
    finally:
        dlg.reject()


def test_the_count_line_names_the_card_use_this_answers_with(app):
    """A refill highlights the first card, so Use this answers with it even if nobody moved to it: the line under
    the cards says which card that is."""
    from ff9mapkit.workspace import fieldcards
    dlg = _cards(app)
    try:
        dlg.q.setText("cargo")
        cur = dlg.listw.currentItem()
        fid = cur.data(Qt.ItemDataRole.UserRole)
        name = next(e.name for e in fieldcards.field_entries() if e.id == fid)
        text = dlg.info.text()
        assert text.startswith(f"{dlg.listw.count()} fields") and name in text and f"#{fid}" in text, text
    finally:
        dlg.reject()


def test_the_card_grid_answers_enter_itself(app):
    dlg = _cards(app)
    eat = _EatReturn(dlg)
    dlg.installEventFilter(eat)
    dlg.q.setText("cargo")
    dlg.listw.setFocus()
    first = str(dlg.listw.item(0).data(Qt.ItemDataRole.UserRole))
    QTest.keyClick(dlg.listw, Qt.Key.Key_Return)
    assert dlg.result == first, "Enter on a card only answered through the default button"


def test_enter_with_one_match_picks_it(app):
    """REGRESSION PIN (passes with or without the D5 fix): the lone-match Enter that always worked still does,
    now that the event filter owns Enter in the search box."""
    from ff9mapkit.workspace import fieldcards
    es = fieldcards.field_entries()
    one = next(e for e in es
               if sum(1 for x in es if e.name.lower() in x.name.lower() or e.name.lower() in x.summary.lower()
                      or e.name.lower() == str(x.id)) == 1)
    dlg = _cards(app)
    dlg.q.setFocus()
    dlg.q.setText(one.name)                            # (one refill, not one per keystroke)
    _pump(app)
    assert dlg.listw.count() == 1
    QTest.keyClick(dlg.q, Qt.Key.Key_Return)
    assert dlg.result == str(one.id)


# ============================================================================ D6: the Ctrl-K palette
_ENTRIES_CALLED = []


def _entries():
    _ENTRIES_CALLED.clear()

    def cb(name):
        return lambda: _ENTRIES_CALLED.append(name)
    return [("Check", "command", cb("check")), ("What is Walkmesh?", "learn", cb("walkmesh")),
            ("Cargo Room", "field", cb("cargo")), ("Go to Battle", "view", cb("battle"))]


def _palette(app):
    from ff9mapkit.workspace.palette import CommandPalette
    p = CommandPalette(None, _entries(), pick_palette("dark"))
    p.show()
    _pump(app)
    return p


def _rows(p):
    return [p.lst.item(i).text() for i in range(p.lst.count())]


@pytest.mark.parametrize("typed, shown", [("action che", "Action  ·  Check"),
                                          ("go to cargo", "Go to  ·  Cargo Room")])
def test_the_filter_matches_the_category_the_row_shows(app, typed, shown):
    p = _palette(app)
    try:
        p.q.setText(typed)
        assert _rows(p) and _rows(p)[0] == shown, (typed, _rows(p))
        QTest.keyClick(p.q, Qt.Key.Key_Return)
        assert len(_ENTRIES_CALLED) == 1
    finally:
        p.close()


def test_a_match_in_the_shown_category_outranks_scattered_letters(app):
    """Typing a category ("learn") puts its rows above a label that merely holds those letters in order."""
    from ff9mapkit.workspace.palette import CommandPalette, rank
    assert rank("learn", "What is Walkmesh?", "learn") < rank("learn", "Lead a run", "command")
    assert rank("go", "Gold rush", "field") < rank("go", "Battle", "view"), "a label match still comes first"
    p = CommandPalette(None, [("Lead a run", "command", lambda: None),
                              ("What is Walkmesh?", "learn", lambda: None)], pick_palette("dark"))
    try:
        p.q.setText("learn")
        assert _rows(p)[0] == "Learn  ·  Walkmesh", _rows(p)
    finally:
        p.close()


def test_no_match_says_so_in_a_row_that_cannot_run(app, pal):
    p = _palette(app)
    try:
        p.q.setText("zqzqzq")
        assert p.lst.count() == 1, "an empty list read as a broken palette"
        row = p.lst.item(0)
        assert "zqzqzq" in row.text() and "matches" in row.text()
        assert not row.flags() & (Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        assert row.foreground().color().name() == pal["muted"].lower(), "the muted ink (AA on every ground)"
        QTest.keyClick(p.q, Qt.Key.Key_Return)
        assert _ENTRIES_CALLED == [] and p.isVisible(), "Enter on the no-match row runs nothing"
        p.q.setText("zq" * 40)
        assert len(p.lst.item(0).text()) < 70, "one short line: the list does not wrap (a long query is cut)"
        p.q.setText("check")
        assert _rows(p) == ["Action  ·  Check"], "the row goes the moment something matches"
    finally:
        p.close()


@pytest.fixture
def win(app, tmp_path, monkeypatch, qt_drain):
    from ff9mapkit.workspace import shell
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    w = shell.Workspace(pick_palette("dark"))
    w._songs_warmed = True
    yield w
    w.close()
    qt_drain()


def test_every_shortcut_hint_is_a_key_the_workspace_binds_and_undo_redo_find_carry_theirs(win):
    from ff9mapkit.workspace.palette import _SHORTCUTS, SHORTCUT_GAP, display_row
    keyboard_sign = "\u2328"                                   # KEYBOARD: an escape, never the glyph
    bound = {sc.key().toString(QKeySequence.SequenceFormat.PortableText) for sc in win.findChildren(QShortcut)}
    rows = {label: display_row(label, kind) for label, kind, _cb in win._command_index()}
    for label in ("Undo", "Redo", "Find in Output (Ctrl+F)"):
        assert label in rows, f"premise: the palette offers {label!r}"
        assert rows[label].endswith(SHORTCUT_GAP + _SHORTCUTS[label]), f"{label!r} shows no shortcut hint"
        assert keyboard_sign not in rows[label], "the keyboard sign paints as a colour emoji (the no-emoji pass)"
    assert rows["Find in Output (Ctrl+F)"].count("Ctrl+F") == 1, "the label's own (Ctrl+F) moved to the hint"
    for label, sc in _SHORTCUTS.items():
        assert sc in bound, f"the palette hints {sc} for {label!r}, a key the Workspace does not bind"
        if label in rows:
            assert rows[label].endswith(f"{SHORTCUT_GAP}{sc}"), rows[label]


# ============================================================================ D7: the prefab name follows the ticks
_ISLE = {"table": "island", "center": [672.0, -608.0], "radius": 60.0, "seed": 5.0, "ground": "desert"}
_PEAK = {"table": "mountain", "center": [664.0, -604.0], "rot": 90.0, "donor": "19,3", "ground": "desert"}


def _steps(rows):
    return [{"row": r, "label": r["table"]} for r in rows]


def test_the_prefab_name_follows_the_ticks_until_the_user_types(app):
    from ff9mapkit.workspace.worldprefabsave import SavePrefabDialog
    dlg = SavePrefabDialog(_steps([_ISLE, _PEAK, {**_ISLE, "ground": "snow"}, {"table": "hill"}]), taken=set())
    item = dlg.list.item
    assert dlg.picked() == [2, 3] and dlg.name_edit.text() == "snow-isle"
    item(2).setCheckState(Qt.CheckState.Unchecked)
    assert dlg.name_edit.text() == "", "a hill alone has no island to name it by (it was 'desert-coast')"
    item(3).setCheckState(Qt.CheckState.Unchecked)
    item(0).setCheckState(Qt.CheckState.Checked)
    item(1).setCheckState(Qt.CheckState.Checked)
    assert dlg.picked() == [0, 1]
    assert dlg.name_edit.text() == "desert-isle", "the name follows the ticked island"
    dlg.name_edit.setFocus()
    dlg.name_edit.selectAll()
    QTest.keyClicks(dlg.name_edit, "my-isle")
    item(1).setCheckState(Qt.CheckState.Unchecked)
    assert dlg.name_edit.text() == "my-isle", "a name the user typed is theirs"
    assert dlg.result_value()["name"] == "my-isle"


def test_a_name_box_the_user_emptied_stays_theirs(app):
    """The review's finding: the box followed the ticks whenever it was EMPTY, so a box the user cleared on purpose
    was refilled by the next tick. Any edit of the user's -- emptying the box too -- ends the following."""
    from ff9mapkit.workspace.worldprefabsave import SavePrefabDialog
    dlg = SavePrefabDialog(_steps([_ISLE, _PEAK, {**_ISLE, "ground": "snow"}]), taken=set())
    assert dlg.name_edit.text() == "snow-isle"
    dlg.name_edit.setFocus()
    dlg.name_edit.selectAll()
    QTest.keyClick(dlg.name_edit, Qt.Key.Key_Backspace)
    assert dlg.name_edit.text() == ""
    dlg.list.item(2).setCheckState(Qt.CheckState.Unchecked)
    dlg.list.item(0).setCheckState(Qt.CheckState.Checked)
    assert dlg.picked() == [0]
    assert dlg.name_edit.text() == "", "a tick refilled the box the user emptied"


def test_a_followed_name_still_steps_past_a_taken_one(app):
    from ff9mapkit.workspace.worldprefabsave import SavePrefabDialog
    dlg = SavePrefabDialog(_steps([_ISLE, {**_ISLE, "ground": "snow"}]), taken={"desert-isle"})
    assert dlg.name_edit.text() == "snow-isle"
    dlg.list.item(1).setCheckState(Qt.CheckState.Unchecked)
    dlg.list.item(0).setCheckState(Qt.CheckState.Checked)
    assert dlg.name_edit.text() == "desert-isle-2"

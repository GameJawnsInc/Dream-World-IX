"""Small-dialog fences, batch 7 (GUI audit): Setup & Health, the animation picker, the disclosure drawer, the
field card picker, the Ctrl-K command palette and Save as prefab.

* D1 -- the Setup & Health console was a fixed 180px that could not give height back, so on a short screen the
  dialog squeezed its HEALTH REPORT instead and the Memoria engine advice was clipped; a re-check never re-fitted
  it. The console now has a floor in lines of its own font and takes the spare height; the report keeps its full
  height when the room allows and scrolls when it does not; every refresh re-fits.
* D2 -- Close offered to kill the engine install partway, which can leave a mix of old and new engine DLLs. It now
  refuses during that step and says why; the ordinary setup step still offers the stop.
* D3 -- the animation picker had no default button, so Enter played the clip (gesture) or opened the stand slot's
  Browse (slots). Enter is Use this now, from the list and from a slot's box.
* D4 -- ``anim.animate_height`` never stopped the animation already running. With motion ON that claim does not
  reproduce (Qt stops a running QPropertyAnimation on the same property when the next starts: a premise pin
  below); the motion-OFF path starts no animation, so a collapse begun with motion on finished after the
  instant expand and hid the body of a drawer that reads open. Both paths stop it now, and the undo grows from
  where the body stands.
* D5 -- the field card picker: Enter in the search box with several matches did nothing. A refill highlights the
  first card, Enter (or Down) moves to the cards, Enter there picks.
* D6 -- the Ctrl-K palette filtered on the label and kind but not the CATEGORY it shows, missed the Undo, Redo and
  Find shortcut hints, and showed an empty list for no match.
* D7 -- Save as prefab named the prefab once, at open; the name now follows the ticked steps until the user types.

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

from PySide6.QtCore import QAbstractAnimation, QObject, QProcess, Qt, Signal   # noqa: E402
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
        assert dlg.console.height() >= dlg.console.minimumHeight()
        assert dlg.report.verticalScrollBar().maximum() > 0, "premise: this report does not fit the room"
        _report_reachable(dlg)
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


def test_premise_the_engine_button_runs_the_step_the_guard_keys_on(app, tmp_path, monkeypatch, report, boxes):
    """PREMISE PIN (passes with or without the D2 fix): the guard keys on the ARGV's ``--install-engine``, and
    the one button that installs the engine puts it there."""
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


def test_use_this_is_the_one_default_and_no_other_button_claims_enter(app, picker):
    for mode in ("gesture", "slots"):
        dlg = picker(mode)
        assert dlg.use_btn.isDefault(), f"{mode}: Use this is the dialog's default"
        others = [b for b in dlg.findChildren(QPushButton) if b is not dlg.use_btn]
        claim = [b.accessibleName() or b.text() for b in others if b.isDefault() or b.autoDefault()]
        assert others and not claim, f"{mode}: these claim Enter on focus: {claim}"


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
    from ff9mapkit.workspace.palette import _SHORTCUTS, display_row
    bound = {sc.key().toString(QKeySequence.SequenceFormat.PortableText) for sc in win.findChildren(QShortcut)}
    rows = {label: display_row(label, kind) for label, kind, _cb in win._command_index()}
    for label in ("Undo", "Redo", "Find in Output (Ctrl+F)"):
        assert label in rows, f"premise: the palette offers {label!r}"
        assert "⌨" in rows[label], f"{label!r} shows no shortcut hint"
    assert rows["Find in Output (Ctrl+F)"].count("Ctrl+F") == 1, "the label's own (Ctrl+F) moved to the hint"
    for label, sc in _SHORTCUTS.items():
        assert sc in bound, f"the palette hints {sc} for {label!r}, a key the Workspace does not bind"
        if label in rows:
            assert rows[label].endswith(f"⌨ {sc}"), rows[label]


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


def test_a_followed_name_still_steps_past_a_taken_one(app):
    from ff9mapkit.workspace.worldprefabsave import SavePrefabDialog
    dlg = SavePrefabDialog(_steps([_ISLE, {**_ISLE, "ground": "snow"}]), taken={"desert-isle"})
    assert dlg.name_edit.text() == "snow-isle"
    dlg.list.item(1).setCheckState(Qt.CheckState.Unchecked)
    dlg.list.item(0).setCheckState(Qt.CheckState.Checked)
    assert dlg.name_edit.text() == "desert-isle-2"

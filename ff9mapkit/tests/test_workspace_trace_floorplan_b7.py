"""Fences for the Trace + Floorplan lane of GUI audit batch 7.

* T1 (audit :209) -- Trace and Floorplan had Undo but no Redo. Each doc keeps a redo stack now
  (pushed by Undo, emptied by any new gesture) behind ``on_redo``; the shell's Redo and
  Ctrl+Shift+Z already route there on these tabs (``_local_undo_doc``), and the toolbar's Redo is
  enabled exactly when there is something to redo -- re-read whenever a doc's stacks move.
* T2 (audit :213) -- the Floorplan chart had no Delete key. Delete/Backspace delete the selected
  door; the chart takes backdrop.py's keyboard grammar so rooms are reachable too (arrows aim a
  crosshair, Enter clicks there, Shift+F10 opens its menu, Delete deletes what is under it).
* T3 (audit :55) -- the Trace session record was written non-atomically and a failed write was
  swallowed with the session marked in sync. It is atomic now, and a failure is said and leaves the
  session unstamped.
* T4 (audit :56) -- one unreadable cut-out PNG during a reopen left the tab half-loaded with no
  project. That cut-out now stays "needs its PNG" and the rest of the session loads.
* T5 (audit :186) -- the Trace id, name and pitch widths, the Cutscene stage's 140 px share and
  its dialogue box's line heights were px numbers that did not hear the text-size dial.

Offscreen. The width/height fences compare a widget against its OWN live font metrics under the
app's real stylesheet at each dial rung -- never against a px constant -- so the offscreen font's
fictional advances cancel out (the real-pixel check is the tab:trace / tab:floorplan snaps). Every
file is written under ``tmp_path``; the prefs store is pinned per test; the game lookup lands on an
empty tmp folder; the Floorplan's deploy pin is a tmp path.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")
pytest.importorskip("PIL")

from PySide6.QtCore import Qt                                            # noqa: E402
from PySide6.QtTest import QTest                                         # noqa: E402
from PySide6.QtWidgets import QApplication                               # noqa: E402

from ff9mapkit import fsutil                                             # noqa: E402
from ff9mapkit import imagefield as IF                                   # noqa: E402
from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.workspace import shell                                    # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc                  # noqa: E402
from ff9mapkit.workspace.floorplandoc import FloorplanDoc                # noqa: E402
from ff9mapkit.workspace.style import qss                                # noqa: E402
from ff9mapkit.workspace.tracedoc import TraceDoc                        # noqa: E402

KIT = Path(__file__).resolve().parents[1]                                # the ff9mapkit checkout
_FLOOR = [(130.0, 200.0), (254.0, 200.0), (364.0, 440.0), (20.0, 440.0)]
# a plain two-room plan that abuts on x = 0 (test_workspace_floorplan's own)
_A = [(-1200, -800), (0, -800), (0, 800), (-1200, 800)]
_B = [(0, -800), (1200, -800), (1200, 800), (0, 800)]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the
    folder exists first (find_game_path trusts only a path that exists) and the fall-through is
    closed. The Floorplan's .ff9deploy.toml pin is a tmp path (it is gitignored and per-checkout)."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(FloorplanDoc, "deploy_pin_path",
                        lambda self: tmp_path / ".ff9deploy.toml")
    return game


def test_the_suite_never_reaches_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert config.find_game_path(None) == _no_real_install.resolve()


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die parked, not under a forced GC pass; a Floorplan's judge debounce is disarmed
    first, so no worker thread outlives its test (test_workspace_floorplan's own teardown)."""
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_debounce", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


class _Run:
    """The run_job seam: records the argv + kwargs, reports 'started'."""

    def __init__(self):
        self.calls = []

    def __call__(self, argv, **kw):
        self.calls.append((list(argv), kw))
        return True


def _photo(tmp_path, size=(800, 600), name="photo.png"):
    from PIL import Image
    p = tmp_path / name
    Image.new("RGB", size, (90, 80, 70)).save(p)
    return p


def _trace(app, tmp_path):
    run = _Run()
    doc = TraceDoc(pick_palette("dark"), KIT, run=run)
    doc.load_image(_photo(tmp_path))
    return doc, run


def _plan(app, **kw):
    doc = FloorplanDoc(pick_palette("dark"), KIT, run=_Run(), **kw)
    doc._debounce.setInterval(3_600_000)           # the sync judge lane only (no stray worker)
    doc.id_box.setText("30500")
    return doc


def _draw(canvas, pts):
    """One room through the canvas's own click seam, CLOSED on the first corner."""
    for p in pts:
        canvas.click_world(*p)
    canvas.click_world(*pts[0])


def _two_rooms_and_a_door(app):
    doc = _plan(app)
    _draw(doc.canvas, _A)
    _draw(doc.canvas, _B)
    doc.tools.set_current("doors")
    doc.judge_now(sync=True)
    doc.canvas.click_world(0, 0)                   # the shared wall: declares (and selects) a door
    assert len(doc._session["doors"]) == 1 and doc._sel_door == 0
    return doc


# ======================================================================= T1: redo on both docs
def test_trace_redo_puts_back_what_undo_took_and_a_new_gesture_forks_it(app, tmp_path):
    doc, _ = _trace(app, tmp_path)
    for n in (1, 2, 3):
        doc.canvas._commit_floor(_FLOOR[:n])       # three gestures, through the canvas's commit
    assert not doc.can_redo()
    doc.on_undo()
    doc.on_undo()
    assert doc._floor == _FLOOR[:1] and doc.can_redo()
    doc.on_redo()
    assert doc._floor == _FLOOR[:2]
    doc.on_redo()
    assert doc._floor == _FLOOR[:3] and not doc.can_redo()
    assert doc.canvas.floor() == _FLOOR[:3]        # the canvas was written too, not just the mirror
    doc.on_undo()
    doc.canvas._commit_floor(_FLOOR[:2] + [(300.0, 430.0)])   # a NEW gesture forks the timeline
    assert not doc.can_redo()
    doc.on_redo()                                  # ...so there is nothing to put back
    assert doc._floor == _FLOOR[:2] + [(300.0, 430.0)]


def test_trace_redo_walks_every_gesture_kind_and_a_new_photo_empties_it(app, tmp_path):
    doc, _ = _trace(app, tmp_path)
    doc.canvas._commit_floor(_FLOOR)
    doc.tools.set_current("floor")
    doc.on_clear()                                 # one gesture: the floor is gone
    assert doc._floor == []
    doc.on_undo()
    assert doc._floor == _FLOOR
    doc.on_redo()                                  # the Clear, put back
    assert doc._floor == [] and doc.canvas.floor() == []
    doc.on_undo()
    assert doc.can_redo()
    doc.load_image(_photo(tmp_path, name="other.png"))
    assert not doc.can_redo(), "a gesture undone on the OLD photo must not come back on the new"


def test_a_failed_attach_keeps_what_redo_could_put_back(app, tmp_path, monkeypatch):
    """Attach pushes its undo step before it reads the PNG and takes it back when the read fails --
    that 'nothing changed' must not empty the redo stack either."""
    doc, _ = _trace(app, tmp_path)
    doc.canvas._commit_floor(_FLOOR)
    monkeypatch.setattr(doc, "_ask_cutout", lambda: None)
    doc._on_contact(230.0, 320.0)                  # a contact, its PNG still owed
    doc.canvas._commit_floor(_FLOOR[:3])
    doc.on_undo()
    assert doc.can_redo()
    junk = tmp_path / "junk.png"
    junk.write_bytes(b"not a png at all")
    monkeypatch.setattr(doc, "_ask_cutout", lambda: str(junk))
    doc.fg_box.setCurrentIndex(0)
    doc.on_fg_attach()
    assert "Could not read junk.png" in doc.status.text()
    assert doc.can_redo()
    doc.on_redo()
    assert doc._floor == _FLOOR[:3]


def test_floorplan_redo_brings_a_door_pair_back_whole(app):
    doc = _two_rooms_and_a_door(app)
    doc.on_undo()
    assert doc._session["doors"] == [] and doc.can_redo()
    doc.on_redo()
    assert len(doc._session["doors"]) == 1
    d = doc._session["doors"][0]
    assert {d["a"], d["b"]} == {"ROOM1", "ROOM2"}
    assert not doc.can_redo()
    assert "redone" in doc.status.fullText()


def test_floorplan_a_new_gesture_empties_redo_and_open_does_too(app, tmp_path):
    doc = _plan(app)
    _draw(doc.canvas, _A)
    _draw(doc.canvas, _B)
    doc.on_undo()
    assert doc.can_redo()
    doc.depth.setValue(300)                        # no door selected: the depth for the NEXT door,
    assert doc.can_redo()                          # not an edit -- redo survives it
    _draw(doc.canvas, [(0, -800), (1200, -800), (1200, -2000)])   # a new room IS a gesture
    assert not doc.can_redo()
    doc.on_redo()
    assert [r["name"] for r in doc._session["rooms"]] == ["ROOM1", "ROOM2"]
    doc.on_undo()
    assert doc.can_redo()
    plan = tmp_path / "floorplan.json"
    plan.write_text(json.dumps({"name": "D", "id_base": 30500, "rooms": [
        {"name": "ONLY", "poly": [list(p) for p in _A]}], "doors": []}), encoding="utf-8")
    doc.load_plan(plan)
    assert not doc.can_redo(), "Open replaces the drawing: nothing of the old one may come back"


def test_trace_an_undo_after_a_redo_steps_back_exactly_one(app, tmp_path):
    """Redo puts what it replaced back on the UNDO stack: undo -> redo -> undo lands where the
    first undo did -- never two steps back -- and that gesture can be redone again."""
    doc, _ = _trace(app, tmp_path)
    for n in (1, 2, 3):
        doc.canvas._commit_floor(_FLOOR[:n])
    doc.on_undo()
    doc.on_redo()
    assert doc._floor == _FLOOR[:3]
    doc.on_undo()
    assert doc._floor == _FLOOR[:2], "an Undo after a Redo must take back exactly one gesture"
    assert doc.can_redo()
    doc.on_undo()
    assert doc._floor == _FLOOR[:1]
    doc.on_redo()
    doc.on_redo()
    assert doc._floor == _FLOOR[:3] and doc.canvas.floor() == _FLOOR[:3]


def test_floorplan_an_undo_after_a_redo_steps_back_exactly_one(app):
    doc = _plan(app)
    _draw(doc.canvas, _A)
    _draw(doc.canvas, _B)
    doc.on_undo()
    doc.on_redo()
    assert [r["name"] for r in doc._session["rooms"]] == ["ROOM1", "ROOM2"]
    doc.on_undo()
    assert [r["name"] for r in doc._session["rooms"]] == ["ROOM1"], \
        "an Undo after a Redo must take back exactly one gesture"
    assert doc.can_redo()
    doc.on_undo()
    assert doc._session["rooms"] == []


def test_floorplan_a_placed_corner_empties_redo(app):
    """Undo treats a half-drawn outline as the newest gesture, so placing its first corner IS a new
    gesture: Redo must not bring back the room the Undo took with the stray corner still pending."""
    doc = _plan(app)
    _draw(doc.canvas, _A)
    doc.on_undo()
    assert doc.can_redo()
    doc.canvas.click_world(0, -800)                # the first corner of a NEW outline
    assert doc.canvas.pending() == [(0, -800)]
    assert not doc.can_redo()
    doc.on_redo()                                  # nothing to put back
    assert doc._session["rooms"] == [] and doc.canvas.pending() == [(0, -800)]


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    from ff9mapkit import prefs
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    w.floorplan_doc._debounce.setInterval(3_600_000)
    yield w
    w.hide()


def test_the_toolbar_redo_is_truthful_on_the_trace_tab(win, app, tmp_path):
    """Redo was hard-disabled here ('Trace has no redo'). It is enabled exactly when the trace
    has something to redo -- and that is re-read when the TRACE's stacks move, not only on a tab
    switch (the doc's on_history hook), or the button would lie until the author left the tab."""
    td = win.trace_doc
    win.tabs.setCurrentWidget(td)
    assert not win.act_undo.isEnabled() and not win.act_redo.isEnabled()
    td.load_image(_photo(tmp_path))
    td.canvas._commit_floor(_FLOOR[:1])
    td.canvas._commit_floor(_FLOOR[:2])
    assert win.act_undo.isEnabled() and not win.act_redo.isEnabled()
    win.act_undo.trigger()
    assert td._floor == _FLOOR[:1]
    assert win.act_redo.isEnabled() and "trace" in win.act_redo.toolTip().lower()
    win.act_redo.trigger()
    assert td._floor == _FLOOR[:2] and not win.act_redo.isEnabled()
    win.act_undo.trigger()
    td.canvas._commit_floor(_FLOOR[:1] + [(300.0, 430.0)])    # a new gesture: nothing to redo
    assert not win.act_redo.isEnabled()


def test_ctrl_shift_z_redoes_the_floorplan_through_the_window(win, app):
    """The real key, through the window's shortcut map, on the Floorplan chart: Ctrl+Z takes the
    room back, Ctrl+Shift+Z puts it back -- and the toolbar says so in between."""
    fp = win.floorplan_doc
    win.show()
    win.activateWindow()
    win.tabs.setCurrentWidget(fp)
    _draw(fp.canvas, _A)
    assert win.act_undo.isEnabled() and not win.act_redo.isEnabled()
    fp.canvas.setFocus()
    app.processEvents()
    QTest.keyClick(fp.canvas, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    app.processEvents()
    assert fp._session["rooms"] == [] and win.act_redo.isEnabled()
    QTest.keyClick(fp.canvas, Qt.Key.Key_Z,
                   Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    app.processEvents()
    assert [r["name"] for r in fp._session["rooms"]] == ["ROOM1"]
    assert not win.act_redo.isEnabled() and win.tabs.currentWidget() is fp


# ======================================================================= T2: the Floorplan keys
@pytest.mark.parametrize("key", [Qt.Key.Key_Delete, Qt.Key.Key_Backspace])
def test_delete_and_backspace_delete_the_selected_door(app, key):
    doc = _two_rooms_and_a_door(app)
    doc.canvas.setFocus()
    QTest.keyClick(doc.canvas, key)
    assert doc._session["doors"] == [] and doc._sel_door is None
    assert "deleted the ROOM1–ROOM2 door" in doc.status.fullText()
    assert len(doc._session["rooms"]) == 2         # the rooms are not touched
    doc.on_undo()                                  # one Undo brings the pair back whole
    assert len(doc._session["doors"]) == 1


def test_delete_with_no_door_selected_shows_the_crosshair_first(app):
    """A Delete with nothing selected never deletes blind: it shows WHERE the next one acts."""
    doc = _two_rooms_and_a_door(app)
    doc.canvas.click_world(5000, 5000)             # a click on nothing clears the selection
    assert doc._sel_door is None
    QTest.keyClick(doc.canvas, Qt.Key.Key_Delete)
    assert len(doc._session["doors"]) == 1
    assert doc.canvas.kb_point() is not None
    assert "aim with the arrow keys" in doc.status.fullText()


def test_the_keyboard_reaches_rooms(app, monkeypatch):
    """Rooms are reachable without a mouse: the arrows aim a crosshair (+z UP the screen, Shift
    one unit), Enter places a corner there through the click seam, Backspace takes it back,
    Shift+F10 opens the room menu of the room under it, and Delete deletes that room (one Undo
    brings it back). Each key is DELIVERED (QTest through keyPressEvent), not called by name."""
    doc = _plan(app)
    doc.resize(900, 700)
    doc.show()
    app.processEvents()
    _draw(doc.canvas, _A)
    cv = doc.canvas
    cv.fit()                                       # the view centres ROOM1
    cv.setFocus()
    app.processEvents()
    QTest.keyClick(cv, Qt.Key.Key_Right)           # the first arrow shows the crosshair, mid-view
    start = cv.kb_point()
    assert start is not None and cv._pick_room(*start) == 0
    assert cv._hint_full == cv._HINT_KEYS          # ...and the corner chip names the keys
    QTest.keyClick(cv, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    QTest.keyClick(cv, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    aim = cv.kb_point()
    assert aim == (start[0] + 1, start[1] + 1)     # Shift: one unit, and +z is UP the screen
    QTest.keyClick(cv, Qt.Key.Key_Right)
    assert cv.kb_point()[0] - aim[0] == max(1, round(cv.world_tol(8)))   # a plain arrow: 8 px
    QTest.keyClick(cv, Qt.Key.Key_Left)
    asked = []
    monkeypatch.setattr(cv, "_room_menu", lambda ri, gpos: asked.append(ri))
    QTest.keyClick(cv, Qt.Key.Key_F10, Qt.KeyboardModifier.ShiftModifier)
    assert asked == [0], "Shift+F10 opens the menu of the room under the crosshair"
    QTest.keyClick(cv, Qt.Key.Key_Return)          # Enter: the click seam at the crosshair
    assert cv.pending() == [aim]
    QTest.keyClick(cv, Qt.Key.Key_Backspace)       # Backspace: the corner being drawn goes first
    assert cv.pending() == [] and len(doc._session["rooms"]) == 1
    QTest.keyClick(cv, Qt.Key.Key_Delete)          # ...then the room under the crosshair
    assert doc._session["rooms"] == []
    assert "deleted ROOM1" in doc.status.fullText()
    doc.on_undo()
    assert [r["name"] for r in doc._session["rooms"]] == ["ROOM1"]
    doc.hide()


def test_a_held_delete_deletes_once(app):
    """A mouse cannot auto-repeat a click; a held Delete must not empty the plan room by room.
    The press that STARTS the hold deletes the selected door; the repeats it sends after that act
    on nothing at all -- not even the 'aim the crosshair' step a fresh Delete would take next."""
    import copy
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    doc = _two_rooms_and_a_door(app)

    def press(repeat):
        QApplication.sendEvent(doc.canvas, QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Delete, Qt.KeyboardModifier.NoModifier, "", repeat))
    press(True)                                    # an autorepeat alone: nothing
    assert len(doc._session["doors"]) == 1
    press(False)                                   # the hold's first press: the selected door
    assert doc._session["doors"] == [] and len(doc._session["rooms"]) == 2
    after = copy.deepcopy(doc._session)
    for _ in range(5):                             # ...and the key held down after it
        press(True)
    assert doc._session == after and doc.canvas.kb_point() is None


# ======================================================================= T3: the session record
def _armed(app, tmp_path, monkeypatch):
    """A traced session armed for an IN-PLACE regenerate into ``tmp_path/proj``."""
    doc, run = _trace(app, tmp_path)
    doc.canvas._commit_floor(_FLOOR)
    out = tmp_path / "proj"
    out.mkdir()
    doc.name_box.setText("HALL")
    doc.id_box.setText("30791")
    doc._project = {"out": str(out), "name": "HALL", "fid": 30791}
    doc._stamped = False
    return doc, run, out


def test_a_record_that_cannot_be_written_is_said_and_the_session_stays_unstamped(
        app, tmp_path, monkeypatch):
    """Audit :55. The record's name is TAKEN by a folder, so no write can land there. The build
    still starts (a record failure never blocks it), but the tab says the record did not land and
    the session stays unstamped -- the record on disk is not this session's, so nothing may call
    the two in sync, and Open/close must ask before this trace is dropped."""
    doc, run, out = _armed(app, tmp_path, monkeypatch)
    (out / "photo.trace.json").mkdir()
    doc.on_generate()
    assert run.calls, "the build itself still starts"
    assert doc._stamped is False
    assert doc.has_unsaved()
    said = doc.status.text()
    assert "Could not write the session record photo.trace.json" in said
    assert "Regenerate" in said
    assert doc.status.property("state") == "error"


def test_the_record_is_written_atomically(app, tmp_path, monkeypatch):
    """The write goes through fsutil.atomic_write_text (a temp file, then a replace), so a write
    that dies half-way leaves the previous record whole -- spied at the module the tab calls."""
    doc, run, out = _armed(app, tmp_path, monkeypatch)
    real, seen = fsutil.atomic_write_text, []

    def spy(path, text, *a, **kw):
        seen.append(Path(path))
        return real(path, text, *a, **kw)
    monkeypatch.setattr(fsutil, "atomic_write_text", spy)
    doc.on_generate()
    assert seen == [out / "photo.trace.json"]
    rec = json.loads((out / "photo.trace.json").read_text(encoding="utf-8"))
    assert rec["name"] == "HALL" and rec["floor"] == [list(p) for p in _FLOOR]
    assert doc._stamped is True


def _deny_records(monkeypatch):
    """Every .trace.json write fails as a read-only or locked record does on Windows, through the
    module the tab calls (portable: on POSIX a read-only file can still be replaced). Returns the
    switch: ``deny[0] = False`` lets writes land again."""
    real, deny = fsutil.atomic_write_text, [True]

    def write(path, text, *a, **kw):
        if deny[0] and str(path).endswith(".trace.json"):
            raise PermissionError(13, "Access is denied", str(path))
        return real(path, text, *a, **kw)
    monkeypatch.setattr(fsutil, "atomic_write_text", write)
    return deny


def _execute(run):
    """Run the newest recorded job IN-PROCESS -- the real image-field command, through the CLI's
    own parser -- then finish it the way the shell does. Returns the exit code."""
    from ff9mapkit import cli
    argv, kw = run.calls[-1]
    args = cli.build_parser().parse_args(argv[3:])     # past `python -m ff9mapkit`
    code = args.func(args)
    kw["on_finished"](code)
    return code


def test_a_record_failure_is_still_said_after_the_job_finishes(app, tmp_path, monkeypatch):
    """The job's finish line used to replace the failure with 'Changed since the last Generate'
    -- blaming an edit nobody made -- a few seconds after it was said. It stays said (status,
    Inspector, next step) until a record write lands, and then it goes."""
    doc, run, out = _armed(app, tmp_path, monkeypatch)
    deny = _deny_records(monkeypatch)
    doc.on_generate()
    run.calls[-1][1]["on_finished"](0)             # the build finished cleanly
    said = doc.status.text()
    assert "Could not write the session record photo.trace.json (Access is denied)" in said
    assert "Changed since the last Generate" not in said
    assert "Regenerated HALL" in said and doc.status.property("state") == "error"
    assert "session record" in doc.ins_stamp.text()
    assert "Changed since" not in doc.ins_stamp.text()
    assert "session record" in doc.ins_next.text()
    assert doc._stamped is False and doc.has_unsaved()
    deny[0] = False                                # the record can be written again
    doc.on_generate()
    run.calls[-1][1]["on_finished"](0)
    assert "session record" not in doc.status.text()
    assert doc._stamped is True and not doc.has_unsaved()
    assert doc.ins_stamp.text() == "The last Generate has seen every change."


_F2 = [(130.0, 236.0), (254.0, 236.0), (340.0, 420.0), (44.0, 420.0)]


def _generated(app, tmp_path, monkeypatch):
    """A first Generate through the REAL job: the field and its record, both from _FLOOR."""
    run = _Run()
    doc = TraceDoc(pick_palette("dark"), KIT, run=run)
    doc.load_image(_photo(tmp_path))
    doc.canvas._commit_floor(_FLOOR)
    doc.name_box.setText("HALL")
    doc.id_box.setText("30791")
    monkeypatch.setattr(doc, "_ask_out", lambda: str(tmp_path))
    doc.on_generate()
    assert _execute(run) == 0
    out = tmp_path / "photo-field"
    return doc, run, out, out / "photo.trace.json"


def _near(got, want, tol=2.0):
    """Every wanted vertex has a reopened one within ``tol`` canvas px (the field route inverts
    the walkmesh ring, so it is round-tripped, not copied)."""
    return all(min(abs(gx - wx) + abs(gy - wy) for gx, gy in got) <= tol for wx, wy in want)


def test_a_record_a_failed_write_left_behind_is_not_reopened_as_in_sync(
        app, tmp_path, monkeypatch):
    """Audit :55, the hazard itself, across sessions. A Generate whose record write fails still
    rebuilds the field -- so the record on disk is the PREVIOUS session's. Reopened, it was armed
    as in sync, and the next Generate silently wrote the old floor back over the field. The
    field's walkmesh names the session it was built from; a record that names another is older
    than the field, and the session is rebuilt from the field itself."""
    doc, run, out, rec = _generated(app, tmp_path, monkeypatch)
    first = json.loads(rec.read_text(encoding="utf-8"))
    assert first["session"] and first["session"] == IF.generated_session(out)
    same = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    same.open_path(str(rec))                       # a record that IS the field's session
    assert same._stamped and same._floor == _FLOOR and "older" not in same.status.text()

    _deny_records(monkeypatch)
    doc.canvas._commit_floor(_F2)                  # the author reshapes the floor ...
    doc.on_generate()                              # ... and regenerates: the record cannot land
    assert _execute(run) == 0                      # ... but the field is rebuilt from _F2
    assert json.loads(rec.read_text(encoding="utf-8"))["floor"] == [list(p) for p in _FLOOR]

    again = TraceDoc(pick_palette("dark"), KIT, run=_Run())   # a later session reopens it
    again.open_path(str(rec))
    assert again._project is not None and again._project["out"] == str(out)
    assert _near(again._floor, _F2), ("the stale record's floor was armed", again._floor)
    assert again._stamped                          # rebuilt FROM the field: they are in sync
    said = again.status.text()
    assert "photo.trace.json is older than the field" in said and "rebuilt" in said


def test_a_record_ahead_of_its_field_is_reopened_unstamped(app, tmp_path, monkeypatch):
    """The other way round: the record landed, but the job that was to build the field from it
    did not finish. Reopened, it is the author's newest work, so it opens -- but never as in sync
    with a field that does not have it."""
    doc, run, out, rec = _generated(app, tmp_path, monkeypatch)
    doc.canvas._commit_floor(_F2)
    doc.on_generate()                              # the record (_F2) lands ...
    run.calls[-1][1]["on_finished"](2)             # ... and the job is refused: no rebuild
    assert json.loads(rec.read_text(encoding="utf-8"))["floor"] == [list(p) for p in _F2]
    again = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    again.open_path(str(rec))
    assert again._floor == _F2
    assert again._stamped is False and again.has_unsaved()
    said = again.status.text()
    assert "The field on disk was not built from photo.trace.json" in said
    assert "Changed since the last Generate" in said


# ======================================================================= T4: an unreadable cut-out
def test_a_corrupt_cut_out_png_on_reopen_keeps_the_session(app, tmp_path):
    """Audit :56, through the record (.trace.json): the junk PNG's cut-out stays 'needs its PNG'
    and everything else -- the project, its zones, name and id -- loads and is armed."""
    photo = _photo(tmp_path)
    good = tmp_path / "pillar.png"
    from PIL import Image
    Image.new("RGBA", (800, 600), (0, 0, 0, 0)).save(good)
    junk = tmp_path / "crate.png"
    junk.write_bytes(b"\x89PNG but then nothing a reader can use")
    proj = tmp_path / "proj"
    proj.mkdir()
    side = proj / "photo.trace.json"
    side.write_text(json.dumps({
        "image": str(photo), "upright": True, "pitch": 26, "floor": [list(p) for p in _FLOOR],
        "fg": [{"contact": [190, 400], "image": str(junk), "offset": None},
               {"contact": [100, 420], "image": str(good), "offset": None}],
        "regions": [{"kind": "gateway", "to": 4005, "entrance": 0, "message": "...",
                     "quad": [[60, 300], [140, 300], [140, 330], [60, 330]]}],
        "name": "HALL", "id": "30791"}), encoding="utf-8")
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    doc.open_path(str(side))
    assert doc._project is not None and doc._project["out"] == str(proj)
    assert doc.name_box.text() == "HALL" and doc.id_box.text() == "30791"
    assert len(doc._regions) == 1 and doc._regions[0]["to"] == 4005
    assert doc._fg[0]["image"] is None             # the junk one: owed its PNG
    assert doc._fg[1]["image"] == str(good)        # the next one still attached
    said = doc.status.text()
    assert "crate.png" in said and "attach its PNG again" in said
    assert not doc.gen_btn.isEnabled()             # the Generate gate asks for the PNG


def test_a_corrupt_cut_out_png_in_a_compiled_project_keeps_the_session(app, tmp_path):
    """Audit :56, through the field.toml backfill (no record beside it): same rule."""
    import tomllib
    from PIL import Image
    photo = tmp_path / "room.png"
    Image.new("RGB", (1536, 1792), (90, 80, 70)).save(photo)
    fgp = tmp_path / "pillar.png"
    Image.new("RGBA", (1536, 1792), (0, 0, 0, 0)).save(fgp)
    man = IF.build_image_field(photo, _FLOOR, tmp_path / "proj", foreground=[f"{fgp}@159.2,202.9"],
                               name="HALL3", field_id=30779, pitch=21)
    toml = Path(man["toml"])
    layers = tomllib.loads(toml.read_text(encoding="utf-8"))["layers"]
    fg_rel = next(la["image"] for la in layers if la.get("z") != IF.Z_BASE)
    (toml.parent / fg_rel).write_bytes(b"overwritten with junk")
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    doc.open_path(str(toml))
    assert doc._project is not None and doc._project["name"] == "HALL3"
    assert doc.id_box.text() == "30779" and len(doc._floor) == 4
    assert doc._fg and doc._fg[0]["image"] is None
    assert Path(fg_rel).name in doc.status.text()


def _record_with_a_snip(tmp_path, snip):
    photo = _photo(tmp_path)
    proj = tmp_path / "proj"
    proj.mkdir()
    side = proj / "photo.trace.json"
    side.write_text(json.dumps({
        "image": str(photo), "upright": True, "pitch": 26, "floor": [list(p) for p in _FLOOR],
        "fg": [{"contact": [190, 400], "image": str(snip), "offset": [111, 222]}],
        "regions": [], "name": "HALL", "id": "30791"}), encoding="utf-8")
    return side


def _snip_png(path, size=(60, 70)):
    from PIL import Image
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    im.paste((200, 40, 40, 255), (10, 10, size[0] - 10, size[1] - 10))
    im.save(path)


def test_a_reopened_snip_whose_png_was_unreadable_keeps_its_dragged_spot(
        app, tmp_path, monkeypatch):
    """The record keeps where the author DRAGGED a snip. When its PNG could not be read on reopen,
    that spot was dropped with it, so attaching the repaired PNG -- what the status asks for --
    parked the snip at the default spot by its contact, and the next Generate wrote that."""
    snip = tmp_path / "crate.png"
    snip.write_bytes(b"\x89PNG and then nothing a reader can use")
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    doc.open_path(str(_record_with_a_snip(tmp_path, snip)))
    assert doc._fg[0]["image"] is None
    _snip_png(snip)                                # the author repairs the file ...
    monkeypatch.setattr(doc, "_ask_cutout", lambda: str(snip))
    doc.fg_box.setCurrentIndex(0)
    doc.on_fg_attach()                             # ... and attaches it again, as told
    f = doc._fg[0]
    assert f["image"] == str(snip) and f["kind"] == "snip"
    assert f["offset"] == (111.0, 222.0), f["offset"]
    assert "session record" in doc.status.text()   # the teach note says where it went


def test_a_full_frame_attached_in_its_place_takes_no_spot(app, tmp_path, monkeypatch):
    """Another file attached instead -- a full frame, which has no spot -- does not inherit the
    snip's: it is classified as itself."""
    snip = tmp_path / "crate.png"
    snip.write_bytes(b"junk")
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    doc.open_path(str(_record_with_a_snip(tmp_path, snip)))
    frame = tmp_path / "frame.png"
    _snip_png(frame, size=(800, 600))              # the photo's own shape: a registered frame
    monkeypatch.setattr(doc, "_ask_cutout", lambda: str(frame))
    doc.fg_box.setCurrentIndex(0)
    doc.on_fg_attach()
    assert doc._fg[0]["kind"] == "full" and doc._fg[0]["offset"] is None


# ======================================================================= T5: the text-size dial
def _sheet(w, scale):
    w.setStyleSheet(qss(pick_palette("dark"), "comfortable", scale))


def _text_room(box, width):
    """``(need, room)`` for ``box``'s own text at ``width``: what QLineEdit::paintEvent needs to
    draw it UNSCROLLED -- its advance, the 1 px cursor and the font's overhanging bearings -- and
    the line it has for it: the STYLE's own contents rect (SE_LineEditContents, under the live
    sheet's border and padding) minus the text margins and Qt's 2 px margin each side. Read off
    the widget, never re-derived from the formula under test."""
    from PySide6.QtGui import QFontMetricsF
    from PySide6.QtWidgets import QStyle, QStyleOptionFrame
    box.resize(width, box.sizeHint().height())
    opt = QStyleOptionFrame()
    box.initStyleOption(opt)
    opt.rect = box.rect()
    r = box.style().subElementRect(QStyle.SubElement.SE_LineEditContents, opt, box)
    tm = box.textMargins()
    fm = box.fontMetrics()
    need = (round(QFontMetricsF(box.font()).horizontalAdvance(box.text())) + 1
            + max(0, -fm.minLeftBearing()) + max(0, -fm.minRightBearing()))
    return need, r.width() - tm.left() - tm.right() - 2 * 2


@pytest.mark.parametrize("scale", [100, 125, 150])
def test_the_trace_id_and_name_boxes_hold_their_text_at_every_dial_rung(app, scale):
    """The live dial: the app sheet re-renders at the new rung and the shell calls set_scale.
    Each box, squeezed to its MINIMUM width, must still draw its own text whole at that rung.
    (The first cut sized the chrome as sizeHint minus the advance of seventeen x's; Qt counts one
    x advance times 17 and the 1 px cursor, so at 100% the box cut the last digit of 32767.)"""
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    _sheet(doc, scale)
    doc.set_scale(scale)
    for box, text in ((doc.id_box, "32767"), (doc.name_box, "PICTURE")):
        box.setText(text)
        need, room = _text_room(box, box.minimumWidth())
        assert need <= room, (scale, box.accessibleName(), box.minimumWidth(), need, room)
        assert box.maximumWidth() >= box.minimumWidth()


def test_the_trace_widths_follow_the_dial_and_a_tab_built_before_its_sheet(app):
    """The pitch slider's floor grows with the readout's font (it was a flat 140), and a tab
    constructed BEFORE the app sheet reached it re-measures on its first show."""
    doc = TraceDoc(pick_palette("dark"), KIT, run=_Run())
    _sheet(doc, 100)
    doc.set_scale(100)
    w100, f100 = doc.pitch.minimumWidth(), doc.pitch_label.fontMetrics().horizontalAdvance("0")
    _sheet(doc, 150)
    doc.set_scale(150)
    w150, f150 = doc.pitch.minimumWidth(), doc.pitch_label.fontMetrics().horizontalAdvance("0")
    assert f150 > f100
    assert w150 / w100 == pytest.approx(f150 / f100, rel=0.1), (w100, w150, f100, f150)

    late = TraceDoc(pick_palette("dark"), KIT, run=_Run(), scale=150)
    _sheet(late, 150)                              # the sheet arrives after construction ...
    late.show()                                    # ... and the first show measures under it
    app.processEvents()
    late.id_box.setText("32767")
    need, room = _text_room(late.id_box, late.id_box.minimumWidth())
    assert need <= room, (late.id_box.minimumWidth(), need, room)
    late.hide()


_GLEN = """[field]
id = 30998
name = "GLEN"
area = 11

[camera]
borrow = "c.bgx"

[player]
spawn = [0, 0]

[[npc]]
name = "Cid"
model = "GEO_SUB_F0_CID"
pos = [0, 400]

[[cutscene]]
actors = ["Cid"]
requires_scenario = 100
steps = [
  { say = "First line.", speaker = "Cid" },
  { wait = 30 },
]
"""


def test_the_cutscene_dialogue_box_follows_the_dial_on_the_real_route(app, tmp_path):
    """The step editor is PARENTLESS until a step opens and seats it, so while it is unseated it
    is outside the window's stylesheet: a dial change measures the stale font then. The real
    route: the WINDOW's sheet changes (never the editor's own), the dial moves with no step open,
    THEN a step opens -- the box must be five lines of the font it shows in (its showEvent
    measures it). And with the editor seated, a later dial change re-measures it at once
    (set_scale)."""
    import tomllib
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    host = QWidget()                               # the window: the one sheet, as the shell's
    doc = CutsceneDoc(pick_palette("dark"))
    QVBoxLayout(host).addWidget(doc)
    host.resize(1000, 900)
    _sheet(host, 100)
    host.show()
    p = tmp_path / "GLEN.field.toml"
    p.write_text(_GLEN, encoding="utf-8")
    doc.show_field("GLEN", tomllib.loads(_GLEN), p)
    app.processEvents()
    assert doc.editor.parent() is None             # no step open: unseated
    _sheet(host, 150)                              # the dial moves ...
    doc.set_scale(150)
    doc._edit_step(0)                              # ... and THEN a step opens, seating the editor
    app.processEvents()
    vt = doc.editor.value_text
    lo, hi = doc.editor.TEXT_LINES
    line150 = vt.fontMetrics().lineSpacing()
    assert vt.isVisible()
    # (the box is as tall as its text within TEXT_LINES; this step's one line sits on the floor)
    assert vt.minimumHeight() == vt.maximumHeight() == doc.editor.text_box_height(lo)
    pad150 = vt.height() - lo * line150                # the frame and margins around the two lines
    assert 0 < pad150 < 2 * line150, (vt.height(), line150)
    _sheet(host, 100)                              # seated and shown: the dial moves back
    doc.set_scale(100)
    line100 = vt.fontMetrics().lineSpacing()
    assert line100 < line150, "the probe must change the font"
    assert vt.minimumHeight() == doc.editor.text_box_height(lo), (vt.minimumHeight(), line100)
    assert vt.height() - lo * line100 == pad150, "the lines follow the dial; the frame does not"
    host.hide()
    doc.instruments.setParent(None)


def _split_height(doc, app, h):
    """Make the Cutscene tab's ladder / stage split ``h`` px tall, by resizing the DOC around it.
    These fences used to pin it with ``setFixedHeight``; a QSplitter re-derives its own size limits
    from its panes whenever one of them re-lays out, and the stage pane (a header over the canvas)
    has a layout of its own now, so that pin is dropped at the next event."""
    for _ in range(4):
        doc.resize(doc.width(), doc.height() - (doc._vsplit.height() - h))
        app.processEvents()
    assert doc._vsplit.height() == h, doc._vsplit.height()


def test_the_cutscene_stage_keeps_its_share_in_dial_units(app):
    """Opening a panel gives the ladder up to 300 px AT 100% and the stage keeps its own share --
    which was a flat 140 px while every other floor in the method heard the dial."""
    doc = CutsceneDoc(pick_palette("dark"), scale=150)
    doc.resize(900, 900)
    doc.show()
    doc._stack.setCurrentWidget(doc._content)
    doc.pin_stage(True)                            # the share is the OPEN stage's (it folds otherwise)
    app.processEvents()
    _split_height(doc, app, 600)                   # a pane where the guard and the stage compete
    doc._vsplit.setSizes([100, 500])
    app.processEvents()
    total = sum(doc._vsplit.sizes())
    k = 1.5
    assert total - int(300 * k) < int(CutsceneDoc.STAGE_KEEP * k), "the probe must make them compete"
    doc.settings_btn.blockSignals(True)
    doc.settings_btn.setChecked(True)
    doc.settings_btn.blockSignals(False)
    doc._balance_split(opened=True)
    app.processEvents()
    assert doc._vsplit.sizes()[1] >= int(CutsceneDoc.STAGE_KEEP * k), doc._vsplit.sizes()
    doc.hide()


def _panel_open_at_100(app):
    """A Cutscene tab at 100% with Scene settings open and its split set as the panel opened."""
    doc = CutsceneDoc(pick_palette("dark"), scale=100)
    doc.resize(900, 900)
    doc.show()
    doc._stack.setCurrentWidget(doc._content)
    doc.pin_stage(True)                            # the author has the stage open (it folds otherwise)
    app.processEvents()
    _split_height(doc, app, 520)
    doc.settings_btn.blockSignals(True)
    doc.settings_btn.setChecked(True)
    doc.settings_btn.blockSignals(False)
    doc._balance_split(opened=True)
    app.processEvents()
    return doc


def test_a_dial_change_with_a_panel_open_keeps_the_stage_share_at_the_new_rung(app):
    """The panel's guard was applied only when a panel OPENED, so the dial's share never reached
    it: set_scale's balance returned early while a panel was open -- the one state STAGE_KEEP
    governs. The dial moves; then the pane re-lays out smaller (the new font grows what sits
    around it); the stage must hold STAGE_KEEP at the NEW rung through it."""
    doc = _panel_open_at_100(app)
    assert doc._vsplit.sizes()[1] >= CutsceneDoc.STAGE_KEEP
    doc.set_scale(150)                             # the dial ...
    app.processEvents()
    _split_height(doc, app, 400)                   # ... and the re-layout after it
    app.processEvents()
    keep = int(CutsceneDoc.STAGE_KEEP * 1.5)
    assert doc._vsplit.sizes()[1] >= keep, (doc._vsplit.sizes(), keep)
    doc.hide()
    doc.instruments.setParent(None)


def test_a_dial_change_keeps_a_split_the_author_dragged(app):
    """Under a split the author DRAGGED, a dial change re-derives only the stage's share at the
    new rung -- it does not haul the ladder back up to the panel's guard."""
    doc = _panel_open_at_100(app)
    doc._vsplit.setSizes([120, 400])               # the author drags the ladder small ...
    doc._split_dragged()                           # (splitterMoved: a real drag only)
    app.processEvents()
    ladder = doc._vsplit.sizes()[0]
    doc.set_scale(150)
    app.processEvents()
    app.processEvents()
    assert doc._vsplit.sizes()[0] == ladder, doc._vsplit.sizes()
    doc.hide()
    doc.instruments.setParent(None)

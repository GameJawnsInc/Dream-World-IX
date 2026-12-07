"""Fences for GUI-audit batch 6, lane floorplan_tuning: the Floorplan tab (rows C1-C4) and the journey
Tuning dialog (row C5). One fence per fixed behaviour; each was proven to FAIL on the unfixed file.

Offscreen and behaviour-only (no width claim). Nothing here reaches the developer's machine: every
compose writes under ``tmp_path``, the run_job seam is a recorder (no process starts), the worktree's
``.ff9deploy.toml`` is aimed at ``tmp_path``, the thumbs gate stays shut, the Workspace tests lean on the
root conftest's prefs pin, and every install lookup a Workspace makes lands on an empty tmp game folder
with the deploy undo cache under tmp (``_no_real_install``, fenced by
``test_no_test_here_finds_the_real_install``).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from PySide6.QtCore import QProcess, Qt                               # noqa: E402
from PySide6.QtTest import QTest                                      # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit        # noqa: E402

from ff9mapkit import floorplan as FP                                 # noqa: E402
from ff9mapkit.editor.theme import pick_palette                       # noqa: E402
from ff9mapkit.workspace.floorplandoc import FloorplanDoc             # noqa: E402
from ff9mapkit.workspace.tuningdialog import TuningDialog             # noqa: E402

KIT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolate(monkeypatch, tmp_path, qt_drain):
    """The worktree id pin is aimed at tmp (it is gitignored and carries a live band), and the judge
    debounce is disarmed before the widgets are parked -- a timer left armed starts a worker thread in
    somebody else's teardown (test_workspace_floorplan's own teardown law)."""
    monkeypatch.setattr(FloorplanDoc, "deploy_pin_path", lambda self: tmp_path / ".ff9deploy.toml")
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_debounce", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: a Workspace looks for the game while it builds (the Build tab's deployed list,
    the Co-op card, the Models card, the health probe -- all through ``config.find_game_path``) and lists the
    main repo's ``tools/scroll_out``. Every lookup lands on an EMPTY tmp game folder (made first:
    find_game_path trusts a path only when it exists), the fall-through (user config, registry, Steam, the
    default path) is closed, the mod-folder probe answers "no game", and the undo cache is a tmp folder."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return game, scroll


def test_no_test_here_finds_the_real_install(app, _no_real_install):
    """The pin above, proven on the call sites a Workspace spends: find_game_path answers the empty tmp game,
    and the Build tab's deployed-list scan reads only tmp paths."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    from ff9mapkit.workspace import builddoc
    from ff9mapkit.workspace.shell import Workspace
    game, scroll = _no_real_install
    assert config.find_game_path(None) == game.resolve()
    seen = []
    real = jobs.scan_deployed_reverts

    def spy(dp, scroll_dir, **kw):
        seen.append((dp, scroll_dir))
        return real(dp, scroll_dir, **kw)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(builddoc.jobs, "scan_deployed_reverts", spy)
        win = Workspace(pick_palette("dark"))
        try:
            assert seen, "the Build tab never scanned: this proves nothing"
            for dp, scroll_dir in seen:
                assert dp is None or Path(dp).resolve().is_relative_to(game.resolve()), dp
                assert scroll_dir is None or Path(scroll_dir) == scroll, scroll_dir
        finally:
            win.hide()


class _Run:
    """The run_job seam: records, reports started (or refused, with ``started=False``)."""

    def __init__(self, started=True):
        self.calls = []
        self.started = started

    def __call__(self, argv, **kw):
        self.calls.append((list(argv), kw))
        return self.started


def _doc(app, *, run=None, busy=None, id_base="30500"):
    run = run or _Run()
    doc = FloorplanDoc(pick_palette("dark"), KIT, run=run, busy=busy)
    doc._debounce.setInterval(3_600_000)               # the sync judge lane only
    if id_base:
        doc.id_box.setText(id_base)
    return doc, run


def _draw(canvas, pts):
    for p in pts:
        canvas.click_world(*p)
    canvas.click_world(*pts[0])


def _status(doc):
    return doc.status.fullText()


_A = [(-1200, -800), (0, -800), (0, 800), (-1200, 800)]
_B = [(0, -800), (1200, -800), (1200, 800), (0, 800)]
_LOOSE = [(3000, 3000), (3600, 3000), (3600, 3600)]     # three corners of an unclosed outline


# ====================================================================== C1: the half-drawn outline
def test_c1_undo_takes_back_a_pending_corner_before_a_finished_room(app):
    """Draw ROOM1, place 3 corners, press Undo: the newest corner goes, ROOM1 stays."""
    doc, _ = _doc(app)
    _draw(doc.canvas, _A)
    for p in _LOOSE:
        doc.canvas.click_world(*p)
    assert len(doc.canvas.pending()) == 3
    doc.on_undo()
    assert [r["name"] for r in doc._session["rooms"]] == ["ROOM1"], \
        "Undo removed the finished room the author was not touching"
    assert doc.canvas.pending() == [_LOOSE[0], _LOOSE[1]]
    assert "2 corners left" in _status(doc)
    doc.on_undo()
    doc.on_undo()
    assert doc.canvas.pending() == [] and len(doc._session["rooms"]) == 1
    doc.on_undo()                                       # NOW the history answers
    assert doc._session["rooms"] == []


def test_c1_a_lone_corner_arms_the_undo_button(app):
    """The button is the visible half of the same Undo: a first corner on an empty history is undoable."""
    doc, _ = _doc(app)
    assert not doc.undo_btn.isEnabled()
    doc.canvas.click_world(*_LOOSE[0])
    assert doc.undo_btn.isEnabled() and doc.clear_btn.isEnabled()
    doc.undo_btn.click()
    assert doc.canvas.pending() == []
    assert not doc.undo_btn.isEnabled()


def test_c1_clear_drops_the_stray_corners(app):
    doc, _ = _doc(app)
    _draw(doc.canvas, _A)
    doc.canvas.click_world(*_LOOSE[0])
    doc.canvas.click_world(*_LOOSE[1])
    doc.on_clear()
    assert doc._session["rooms"] == [] and doc.canvas.pending() == []
    # ...and an outline on an otherwise EMPTY chart, which the old early-out skipped entirely
    doc.canvas.click_world(*_LOOSE[0])
    doc.on_clear()
    assert doc.canvas.pending() == []


def test_c1_open_drops_the_stray_corners(app, tmp_path):
    side = tmp_path / FP.SIDECAR
    side.write_text(json.dumps({"version": 1, "name": "X", "id_base": 30520,
                                "rooms": [{"name": "ROOM1", "poly": _A}], "doors": []}),
                    encoding="utf-8")
    doc, _ = _doc(app)
    doc.canvas.click_world(*_LOOSE[0])
    doc.canvas.click_world(*_LOOSE[1])
    doc.load_plan(side)
    assert doc.canvas.pending() == [], "the old drawing's half-outline survived Open"


def test_c1_a_mode_switch_that_drops_corners_says_so(app):
    doc, _ = _doc(app)
    doc.canvas.click_world(*_LOOSE[0])
    doc.canvas.click_world(*_LOOSE[1])
    doc.tools.set_current("doors")
    assert doc.canvas.pending() == []
    assert "2-corner outline you had not closed was dropped" in _status(doc), _status(doc)
    doc.tools.set_current("rooms")                      # nothing pending: nothing to say
    assert "dropped" not in _status(doc)


def test_c1_the_shells_ctrl_z_takes_back_the_corner(app):
    """The CALL SITE: the toolbar Undo / Ctrl+Z routes to the doc's own on_undo on this tab."""
    from ff9mapkit.workspace.shell import Workspace
    win = Workspace(pick_palette("dark"))
    try:
        doc = win.floorplan_doc
        doc._debounce.setInterval(3_600_000)
        win.tabs.setCurrentWidget(doc)
        app.processEvents()
        _draw(doc.canvas, _A)
        doc.canvas.click_world(*_LOOSE[0])
        doc.canvas.click_world(*_LOOSE[1])
        win.act_undo.trigger()
        assert len(doc._session["rooms"]) == 1 and doc.canvas.pending() == [_LOOSE[0]]
    finally:
        win.hide()


# ====================================================================== C2: a fresh session's Compose
def test_c2_a_fresh_session_never_composes_over_another_dungeon(app, tmp_path):
    """Compose A with defaults, restart, Compose B with defaults: B lands in dungeon-2, A's sidecar is
    untouched, and B inherits none of A's pinned ids or art records."""
    a, run_a = _doc(app)
    _draw(a.canvas, _A)
    _draw(a.canvas, _B)
    a.judge_now(sync=True)
    a._ask_out = lambda: str(tmp_path)
    a.on_compose()
    side_a = tmp_path / "dungeon" / FP.SIDECAR
    assert run_a.calls and side_a.is_file()
    plan_a = FP.load_plan(side_a)                       # what the verb writes back: pinned ids + art
    for i, r in enumerate(plan_a["rooms"]):
        r["id"] = 30600 + i
        r["art"] = {"art/back.png": "a" * 64}
    FP.save_plan(plan_a, side_a)
    before = side_a.read_bytes()

    b, run_b = _doc(app)                                # a FRESH session (the restart)
    _draw(b.canvas, _A)
    b.judge_now(sync=True)
    b._ask_out = lambda: str(tmp_path)
    b.on_compose()
    side_b = tmp_path / "dungeon-2" / FP.SIDECAR
    assert run_b.calls and run_b.calls[0][0][-1] == str(side_b), run_b.calls
    assert side_a.read_bytes() == before, "a fresh session wrote over another dungeon's sidecar"
    got = FP.load_plan(side_b)["rooms"]
    assert all("id" not in r and "art" not in r for r in got), \
        f"B carried A's records by a room-name coincidence: {got}"
    assert "dungeon-2" in _status(b) and "already holds another dungeon" in _status(b)
    b.judge_now(sync=True)
    b.on_compose()                                      # B's own folder from now on: in place
    assert run_b.calls[1][0][-1] == str(side_b)


# ====================================================================== C3: Open's First id box
def test_c3_open_never_keeps_the_previous_files_first_id(app, tmp_path):
    a = tmp_path / "a" / FP.SIDECAR
    b = tmp_path / "b" / FP.SIDECAR
    FP.save_plan({"version": 1, "name": "A", "id_base": 30520,
                  "rooms": [{"name": "ROOM1", "poly": _A}], "doors": []}, a)
    FP.save_plan({"version": 1, "name": "B",                 # hand-written: no id_base
                  "rooms": [{"name": "ROOM1", "poly": _A}], "doors": []}, b)
    doc, _ = _doc(app, id_base="")
    doc.load_plan(a)
    assert doc.id_box.text() == "30520"
    doc.load_plan(b)
    assert doc.id_box.text() == "", "B inherited A's first id"
    assert "id_base" not in doc.plan()


# ====================================================================== C4: Compose while a job runs
def test_c4_compose_while_a_job_runs_writes_nothing_and_says_did_not_start(app, tmp_path):
    doc, run = _doc(app, busy=lambda: True)
    _draw(doc.canvas, _A)
    doc.judge_now(sync=True)
    doc._ask_out = lambda: str(tmp_path)
    doc.on_compose()
    assert not run.calls
    assert not (tmp_path / "dungeon").exists(), "the sidecar was stamped for a compose that never ran"
    assert "did not start" in _status(doc)
    assert doc.has_unsaved()


def test_c4_a_refused_run_unstamps_and_keeps_the_not_composed_warning(app, tmp_path):
    """The belt under the seam: a run that refuses anyway (no busy seam) leaves the drawing unsaved,
    says so, and keeps 'not composed yet' on the line -- a reopened project used to stay stamped."""
    side = tmp_path / "x" / FP.SIDECAR
    FP.save_plan({"version": 1, "name": "X", "id_base": 30520,
                  "rooms": [{"name": "ROOM1", "poly": _A}], "doors": []}, side)
    doc, run = _doc(app, run=_Run(started=False))
    doc.load_plan(side)                                 # stamped: the sidecar IS the state
    assert not doc.has_unsaved()
    doc.judge_now(sync=True)
    doc.on_compose()
    assert run.calls, "fixture: the run was asked"
    assert doc.has_unsaved(), "a refused compose left the session stamped"
    s = _status(doc)
    assert "did not start" in s and "not composed yet" in s, s


def test_c4_the_shell_hands_the_tab_its_job_slot(app, tmp_path):
    """The CALL SITE: the Workspace's Floorplan tab asks the shell's one job slot before writing."""
    from ff9mapkit.workspace.shell import Workspace

    class _Busy:
        def state(self):
            return QProcess.ProcessState.Running

    win = Workspace(pick_palette("dark"))
    try:
        doc = win.floorplan_doc
        doc._debounce.setInterval(3_600_000)
        doc.id_box.setText("30500")
        _draw(doc.canvas, _A)
        doc.judge_now(sync=True)
        doc._ask_out = lambda: str(tmp_path)
        win.proc = _Busy()
        doc.on_compose()
        assert not (tmp_path / "dungeon").exists(), "Compose wrote before the shell refused its job"
        assert "did not start" in _status(doc)
    finally:
        win.proc = None
        win.hide()


def test_a_compose_that_ends_during_a_pending_close_opens_nothing(app, tmp_path, monkeypatch):
    """'Close when it finishes' over a running Compose: the job's finish handed the dungeon to open_campaign,
    which asked the unsaved-work questions (the Cutscene tab's typing among them) for a project switch nobody
    asked for -- and the close then asked them again. The finish opens nothing while the app is closing, and
    the tab says so. The control: with no close pending, the same finish does open it (it reaches the ask)."""
    from ff9mapkit.workspace.shell import Workspace
    win = Workspace(pick_palette("dark"))
    try:
        doc = win.floorplan_doc
        doc._debounce.setInterval(3_600_000)
        camp = tmp_path / "dungeon" / "campaign.toml"
        camp.parent.mkdir()
        camp.write_text("", encoding="utf-8")          # on_composed is handed only a file that exists
        asked = []
        monkeypatch.setattr(win, "_maybe_prompt_unsaved", lambda **k: asked.append(k) or False)
        monkeypatch.setattr(win, "_close_after_job", True)      # what "Close when it finishes" left set
        doc._after_compose(0, camp)                     # the job's on_finished, as _proc_done runs it
        assert asked == [], "a Compose that ended during a pending close asked to switch projects"
        assert win.campaign_path is None
        s = _status(doc)
        assert "not opened" in s and "closing" in s, s
        # ...in words that stay true if the author then cancels the close: the file and the command that opens it
        assert str(camp) in s and "Open Campaign" in s and "is closing" not in s, s
        monkeypatch.setattr(win, "_close_after_job", False)
        doc._after_compose(0, camp)
        assert asked == [{}], "the control: with no close pending, the finish must open the dungeon"
    finally:
        win.hide()


# ====================================================================== C5: the Tuning dialog
def _tuning(app, tuning):
    return TuningDialog(None, pick_palette("dark"), "j1", tuning)


def _edit(dlg, current):
    """The mounted form's line edit currently showing ``current``."""
    hits = [e for e in dlg.host.findChildren(QLineEdit) if e.text() == current]
    assert hits, f"no box shows {current!r}"
    return hits[0]


def test_c5_a_row_switch_on_a_bad_value_holds_the_form_and_names_the_field(app):
    dlg = _tuning(app, {"leveling": [{"level": 1}, {"level": 2}]})
    assert dlg.rows.currentRow() == 0
    _edit(dlg, "1").setText("abc")
    dlg.rows.setCurrentRow(1)
    app.processEvents()
    assert dlg.rows.currentRow() == 0, "the switch left the row with the bad value"
    assert dlg._ctx["idx"] == 0
    assert _edit(dlg, "abc"), "the edit was dropped"
    assert not dlg.err.isHidden() and "Level" in dlg.err.text(), dlg.err.text()
    _edit(dlg, "abc").setText("5")                      # fixed: the refusal follows the edit
    assert dlg.err.isHidden()
    dlg.rows.setCurrentRow(1)
    assert dlg._ctx["idx"] == 1 and dlg.tuning["leveling"][0]["level"] == 5


def test_c5_ok_on_a_blank_required_number_says_which_field(app):
    dlg = _tuning(app, {"leveling": [{"level": 1}]})
    _edit(dlg, "1").setText("")
    dlg._accept()
    assert dlg.result_tuning is None and dlg.result() != QDialog.DialogCode.Accepted
    assert not dlg.err.isHidden(), "OK on a blank required number did nothing, silently"
    assert "Level" in dlg.err.text() and "whole number" in dlg.err.text(), dlg.err.text()


def test_c5_add_on_a_bad_value_refuses_before_the_picker(app):
    dlg = _tuning(app, {"leveling": [{"level": 1}]})
    _edit(dlg, "1").setText("")
    dlg._pick_table = lambda: pytest.fail("Add went on past a form it could not fold")
    dlg._add()
    assert not dlg.err.isHidden() and "Level" in dlg.err.text()
    assert _edit(dlg, ""), "the blank was kept for the author to fix"


def test_c5_the_row_label_follows_the_fold(app):
    dlg = _tuning(app, {"leveling": [{"level": 1}]})
    _edit(dlg, "1").setText("7")
    dlg._pick_table = lambda: None                      # Add folds the form, then the picker is cancelled
    dlg._add()
    assert dlg.tuning["leveling"][0]["level"] == 7
    assert dlg.rows.item(0).text().endswith("7"), dlg.rows.item(0).text()


def test_c5_an_untouched_row_the_form_cannot_read_rides_through(app):
    """The other side of the hold: a hand-written row the form cannot fold (no level) does not trap
    the author when they never touched it -- it rides through OK verbatim, as the dialog promises."""
    dlg = _tuning(app, {"leveling": [{"exp": 5, "note": "kept"}, {"level": 2}]})
    dlg.rows.setCurrentRow(1)
    assert dlg._ctx["idx"] == 1
    dlg._accept()
    assert dlg.result_tuning == {"leveling": [{"exp": 5, "note": "kept"}, {"level": 2}]}


# ====================================================================== review round (the confirmed findings)
def _compose_a(app, tmp_path, *, pin=None):
    """Dungeon A composed with defaults into ``<tmp>/dungeon``; ``pin`` = the ids the verb writes back."""
    a, run_a = _doc(app)
    _draw(a.canvas, _A)
    _draw(a.canvas, _B)
    a.judge_now(sync=True)
    a._ask_out = lambda: str(tmp_path)
    a.on_compose()
    side_a = tmp_path / "dungeon" / FP.SIDECAR
    assert run_a.calls and side_a.is_file()
    if pin is not None:
        plan_a = FP.load_plan(side_a)
        for r, i in zip(plan_a["rooms"], pin):
            r["id"] = i
            r["art"] = {"art/back.png": "a" * 64}
        FP.save_plan(plan_a, side_a)
    return side_a


def test_c2_a_fresh_compose_refuses_a_sibling_dungeons_ids(app, tmp_path):
    """A new folder is not a new id range: B with the same First id would mint exactly A's ids (and
    the verb pins them on its first run). Refused before a byte is written, naming the folder, the
    shared ids and a First id that clears them -- which then composes."""
    _compose_a(app, tmp_path, pin=[30500, 30501])
    b, run_b = _doc(app)
    _draw(b.canvas, _A)
    b.judge_now(sync=True)
    b._ask_out = lambda: str(tmp_path)
    b.on_compose()
    assert not run_b.calls, "B composed onto A's field ids"
    assert not (tmp_path / "dungeon-2").exists(), "the refusal wrote a sidecar anyway"
    s = _status(b)
    assert "did not start" in s and "the dungeon in dungeon already holds" in s, s
    assert "field ids 30500-30501" not in s and "field id 30500," in s, s   # only the SHARED id
    assert "Type 30502 in First id" in s, s
    b.id_box.setText("30502")
    b.judge_now(sync=True)
    b.on_compose()
    assert run_b.calls and run_b.calls[0][0][-1] == str(tmp_path / "dungeon-2" / FP.SIDECAR)


def test_c2_a_never_composed_sibling_claims_its_id_base_run(app, tmp_path):
    """A sibling whose compose never finished pins nothing yet -- it still claims the run its
    id_base will mint the day it composes."""
    _compose_a(app, tmp_path)                           # the recorder never runs the verb: no pins
    b, run_b = _doc(app)
    _draw(b.canvas, _A)
    b.judge_now(sync=True)
    b._ask_out = lambda: str(tmp_path)
    b.on_compose()
    assert not run_b.calls and "30500" in _status(b), _status(b)


def test_c2_the_carry_gate_holds_even_where_a_fresh_session_lands_on_a_taken_folder(app, tmp_path,
                                                                                  monkeypatch):
    """The backstop under ``_free_out``: if a fresh session ever does write into a folder it did not
    open, it still carries none of that sidecar's pinned ids or art records."""
    side_a = _compose_a(app, tmp_path, pin=[30600, 30601])
    monkeypatch.setattr(FloorplanDoc, "_free_out",
                        staticmethod(lambda parent, stem: (parent / stem, None)))
    b, run_b = _doc(app)
    _draw(b.canvas, _A)
    b.judge_now(sync=True)
    b._ask_out = lambda: str(tmp_path)
    b.on_compose()
    assert run_b.calls and run_b.calls[0][0][-1] == str(side_a)
    got = FP.load_plan(side_a)["rooms"]
    assert all("id" not in r and "art" not in r for r in got), \
        f"a sidecar this session does not own lent it records: {got}"


def test_c3_an_open_that_fails_changes_nothing(app, tmp_path):
    """A file whose id_base is not a number used to half-load: the new rooms swapped in, the undo
    stack wiped, and the tab kept the OLD folder -- so the next Compose wrote the new drawing over
    the old dungeon's sidecar. Now Open refuses and the tab is exactly as it was."""
    a = tmp_path / "a" / FP.SIDECAR
    FP.save_plan({"version": 1, "name": "A", "id_base": 30520,
                  "rooms": [{"name": "ROOMA", "poly": _A}], "doors": []}, a)
    b = tmp_path / "b" / FP.SIDECAR
    FP.save_plan({"version": 1, "name": "B", "id_base": "abc",
                  "rooms": [{"name": "ROOMB", "poly": _B}], "doors": []}, b)
    doc, run = _doc(app, id_base="")
    doc.load_plan(a)
    _draw(doc.canvas, _B)                              # an edit: the undo stack holds one step
    assert len(doc._history) == 1
    doc._ask_discard = lambda: True
    doc._ask_open = lambda: str(b)
    doc.on_open()
    assert [r["name"] for r in doc._session["rooms"]] == ["ROOMA", "ROOM1"], doc._session["rooms"]
    assert len(doc._history) == 1, "a failed Open wiped the undo stack"
    assert (doc.name_box.text(), doc.id_box.text()) == ("A", "30520")
    assert doc._project == {"out": str(a.parent)}
    assert "Could not open" in _status(doc) and "id_base" in _status(doc), _status(doc)
    doc.judge_now(sync=True)
    doc.on_compose()
    assert run.calls and FP.load_plan(a)["name"] == "A", "Compose wrote B over A's sidecar"
    assert [r["name"] for r in FP.load_plan(a)["rooms"]] == ["ROOMA", "ROOM1"]


def test_c5_typing_into_a_fresh_rows_form_folds_on_ok(app):
    """The smoke's own path, through the real boxes: Add a row, type into it, OK. The fold runs only
    for an EDITED form, so the edit has to reach it through the widgets' change signals."""
    dlg = _tuning(app, {})
    dlg._pick_table = lambda: "character"
    dlg._add()
    form = dlg.host_lay.itemAt(0).widget()
    boxes = {e.accessibleName(): e for e in form.findChildren(QLineEdit)}
    boxes["Character"].setText("Vivi")
    boxes["Magic"].setText("55")
    dlg._accept()
    assert dlg.result_tuning == {"character": [{"character": "Vivi", "magic": 55}]}, dlg.result_tuning


def test_c5_an_edit_keeps_the_rows_hand_written_keys(app):
    """Folding an edited row lays the form's keys over it; a key the form does not show survives."""
    dlg = _tuning(app, {"leveling": [{"level": 1, "note": "keep me"}]})
    _edit(dlg, "1").setText("2")
    dlg._accept()
    assert dlg.result_tuning == {"leveling": [{"level": 2, "note": "keep me"}]}, dlg.result_tuning


def test_c5_an_arrow_key_off_a_bad_value_keeps_the_selection_on_the_held_row(app):
    """A key (or mouse) press selects the new row AFTER currentRowChanged's slot returns, so the hold
    has to be re-applied once the press finishes. A programmatic setCurrentRow never shows that: this
    drives the view's own key path."""
    dlg = _tuning(app, {"leveling": [{"level": 1}, {"level": 2}]})
    _edit(dlg, "1").setText("abc")
    QTest.keyClick(dlg.rows, Qt.Key.Key_Down)
    app.processEvents()
    assert dlg.rows.currentRow() == 0 and dlg._ctx["idx"] == 0
    assert [dlg.rows.row(i) for i in dlg.rows.selectedItems()] == [0], \
        "row 1 is highlighted while row 0's form (with its bad value) is still mounted"
    assert "Level" in dlg.err.text()

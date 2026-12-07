"""Closing the Workspace, and replacing a document, must not silently throw work away (GUI audit H1 + H3).

* H1 -- the job's QProcess is the window's child, so closing mid-deploy KILLED it mid-write: the slot
  half-written and its revert script possibly never written. closeEvent now asks Wait / Stop / Cancel.
* H3 -- the Battle tab kept every edit in memory with no dirty state: a re-open, a close or F9 dropped it
  (F9 deployed the stale file). BattleDoc.has_unsaved() now exists and the shell's Save All, F9 and close
  prompt all spend it.

Prefs are isolated per test by the root conftest; no test here touches the developer's machine.
"""

from __future__ import annotations

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QProcess                                              # noqa: E402
from PySide6.QtGui import QCloseEvent                                            # noqa: E402
from PySide6.QtWidgets import QApplication                                       # noqa: E402

from ff9mapkit.editor.theme import pick_palette                                  # noqa: E402
from ff9mapkit.workspace import anim                                             # noqa: E402
from ff9mapkit.workspace.battledoc import BattleDoc                              # noqa: E402

_BATTLE = """[battlemap]
bbg = 1

[scene]

[[scene.enemy]]
slot = 0
"""


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, monkeypatch):
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    monkeypatch.setattr(w.world_doc, "shutdown", lambda: None)
    w.show()
    app.processEvents()
    yield w
    p = getattr(w, "proc", None)
    if p is not None and p.state() != QProcess.ProcessState.NotRunning:
        p.kill()
        p.waitForFinished(3000)
    w._close_after_job = False
    w.close()


def _battle(tmp_path, name="battle.toml"):
    p = tmp_path / name
    p.write_text(_BATTLE, encoding="utf-8")
    return p


def _start_sleeper(win):
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(30)"], subject="Deploy to test field 4003")
    assert win.proc.waitForStarted(5000)
    assert win._job_running()


# ------------------------------------------------------------------ H1: a running job
@pytest.mark.parametrize("answer", ["cancel", "wait"])
def test_close_during_a_job_never_kills_it_unless_asked(win, monkeypatch, answer):
    _start_sleeper(win)
    asked = []
    monkeypatch.setattr(win, "_ask_job_close", lambda: asked.append(1) or answer)
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert asked, "a close during a running job must ask"
    assert not ev.isAccepted(), "Cancel and Wait both keep the window (and its job) alive"
    assert win._job_running(), "the job must still be running"
    assert win._close_after_job is (answer == "wait")


def test_wait_closes_the_window_once_the_job_ends(win, app, monkeypatch):
    _start_sleeper(win)
    monkeypatch.setattr(win, "_ask_job_close", lambda: "wait")
    win.closeEvent(QCloseEvent())
    closes = []
    monkeypatch.setattr(win, "close", lambda: closes.append(1) or True)
    win.proc.kill()
    win.proc.waitForFinished(5000)
    for _ in range(20):
        app.processEvents()
        if closes:
            break
    assert closes, "the deferred close must fire after the job finishes"
    assert not win._close_after_job


def test_stop_kills_the_job_and_closes(win, monkeypatch):
    _start_sleeper(win)
    monkeypatch.setattr(win, "_ask_job_close", lambda: "stop")
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted()
    assert not win._job_running() and win._stopped, "Stop must end the job, and its verdict reads Stopped"


def test_close_with_no_job_does_not_ask(win, monkeypatch):
    monkeypatch.setattr(win, "_ask_job_close", lambda: pytest.fail("nothing is running -- no question"))
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted()


# ------------------------------------------------------------------ H3: the Battle tab's unsaved state
def test_browsing_nodes_is_not_an_edit(app, tmp_path):
    """The dirty check must not cry wolf: mounting each node folds nothing it was not given."""
    doc = BattleDoc(pick_palette("dark"))
    assert doc.load(str(_battle(tmp_path)))
    for r in range(doc.nodes.count()):
        doc.nodes.setCurrentRow(r)
    assert not doc.has_unsaved()


def test_an_added_enemy_is_unsaved_until_save(app, tmp_path):
    p = _battle(tmp_path)
    doc = BattleDoc(pick_palette("dark"))
    assert doc.load(str(p))
    doc._add_enemy()
    assert doc.has_unsaved()
    assert doc.save()
    assert not doc.has_unsaved()
    assert p.read_text(encoding="utf-8").count("[[scene.enemy]]") == 2


def test_reopening_over_unsaved_edits_asks(app, tmp_path, monkeypatch):
    first, second = _battle(tmp_path), _battle(tmp_path, "other.toml")
    doc = BattleDoc(pick_palette("dark"))
    assert doc.load(str(first))
    doc._add_enemy()
    monkeypatch.setattr(doc, "_ask_unsaved", lambda: "cancel")
    assert not doc.load(str(second)), "Cancel keeps the open battle"
    assert doc.path == first and doc.has_unsaved()
    monkeypatch.setattr(doc, "_ask_unsaved", lambda: "save")
    assert doc.load(str(second))
    assert doc.path == second and not doc.has_unsaved()
    assert first.read_text(encoding="utf-8").count("[[scene.enemy]]") == 2, "Save wrote the edit first"


def test_the_shell_saves_and_guards_a_dirty_battle(win, tmp_path, monkeypatch):
    p = _battle(tmp_path)
    assert win.battle.load(str(p))
    win.battle._add_enemy()
    win._save_all()
    assert not win.battle.has_unsaved(), "Save All writes the battle.toml too"
    assert p.read_text(encoding="utf-8").count("[[scene.enemy]]") == 2

    win.battle._add_enemy()
    monkeypatch.setenv("QT_QPA_PLATFORM", "windows")   # read by the guards only: the app is already built
    monkeypatch.setattr(win.battle, "_ask_unsaved", lambda: "cancel")
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert not ev.isAccepted(), "closing over an unsaved battle asks, and Cancel keeps the window"
    monkeypatch.setattr(win.battle, "_ask_unsaved", lambda: "discard")
    ev = QCloseEvent()
    win.closeEvent(ev)
    assert ev.isAccepted()


# ------------------------------------------------------------------ batch 2: a refused node fold
def test_an_invalid_form_keeps_its_node_and_blocks_an_add(app, tmp_path, monkeypatch):
    """A node switch, or an Add, with an invalid value on the form dropped every edit on it."""
    doc = BattleDoc(pick_palette("dark"))
    assert doc.load(str(_battle(tmp_path)))
    enemy_row = next(r for r, n in enumerate(doc._nodes) if n[0] == "enemy")
    doc.nodes.setCurrentRow(enemy_row)
    doc._touched = True                                # the author typed...
    monkeypatch.setattr(doc, "_fold", lambda ctx: False)   # ...something that does not parse
    doc.nodes.setCurrentRow(0)
    assert doc.nodes.currentRow() == enemy_row, "the list must stay on the form with the bad value"
    assert doc._ctx["kind"] == "enemy"
    n = len(doc._enemies())
    doc._add_enemy()
    assert len(doc._enemies()) == n, "an Add must not replace a form it could not fold"

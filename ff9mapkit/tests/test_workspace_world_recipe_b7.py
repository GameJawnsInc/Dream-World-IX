"""World-tab recipe GUI fixes, batch 7 (``workspace/worldrecipe.py``, ``workspace/worlddoc.py``,
``workspace/worldforest.py``, ``world/draft.py``): an edit's lift, every put-back step's draft work and a Cancel edit's
undoing run on the bar's worker with the bar held, a cancel never waits on the window's thread and is refused once the
edit closes (GUI audit :441); the open card answers Esc and Ctrl+Enter (:207); and an edit another live Workspace holds
is never cancelled under it -- only a dead owner's is -- nor written under: the bar's Undo and Redo and a card's
Accept, Promote, Revert promote and Discard ask the draft's hold live at the write, and a card holds it while it
writes (:100).

Hermetic: every install and draft is a tmp tree (``_pin`` and ``_no_real_install`` close the real-install
fall-through), every job is a scripted or in-process runner, the stock context is a seam, and "another Workspace in
another process" is a child python that holds the draft's lock and is killed. Offscreen: behaviour and data only, no
geometry claim."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")

from ff9mapkit.editor.theme import pick_palette                         # noqa: E402
from ff9mapkit.world import draft as D                                  # noqa: E402

from .test_world_forestedit import _no_real_install  # noqa: E402,F401  (autouse: no real install)
from .test_worldcoast import _pin  # noqa: E402,F401  (autouse: the install guard)
from .test_worldrecipe import T00, T10, InProcess, _draft, _tree      # noqa: E402

PAL = pick_palette("dark")
FOREST = {"table": "forest", "center": [26.0, -26.0], "donor": "15,15"}
FAR = {"table": "mountain", "center": [1000.0, -1000.0], "donor": "0,0"}     # reads blocks far from (0, 0)
SINK = {"table": "sink", "at": [90.0, -26.0]}                                 # its window rings (1, 0): (0, 0) too


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _put(d, cells, writes, row, label):
    D.begin_step(d, cells)
    for rel, data in writes.items():
        (d / rel).write_bytes(data)
    return D.commit_step(d, dict(row), label)


def _three(tmp_path):
    """A draft of three steps: a forest at (0, 0); a mountain at (1, 0) whose read window is far from (0, 0) (it
    replays once the forest goes); a sink at (1, 0) whose window rings (0, 0) (composed again: a whole-map step)."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    _put(d, [(1, 0)], {T10: b"mountain"}, FAR, "mountain two")
    _put(d, [(1, 0)], {T10: b"sunk"}, SINK, "sink three")
    return game, src, d


class Composes:
    """The put-back's world-fuse job, scripted: it writes the sink's block again and ends, as JobRunner hands back."""

    def __init__(self, d, data=b"sunk again"):
        self.d, self.data, self.argvs = d, data, []

    def start(self, argv, cwd, done):
        self.argvs.append([str(a) for a in argv])
        (self.d / T10).write_bytes(self.data)
        done(0, "")

    def kill(self):
        pass

    def busy(self):
        return False


def _bar(game, src, tmp_path, runner, **kw):
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    kw.setdefault("ask", lambda *a: True)
    return RecipeBar(PAL, game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                     drafts_root=tmp_path / "drafts", **kw)


def _threads(monkeypatch, tmp_path, names=("begin_edit", "replay", "begin_step", "commit_step", "finish_edit",
                                           "abort_step")):
    """Which thread each draft call ran on: name -> [True for the window's thread, ...] (this test's drafts only)."""
    where = {}

    def seen(name, real):
        def fn(*a, **k):
            if any(str(tmp_path) in str(v) for v in list(a) + list(k.values())):
                where.setdefault(name, []).append(threading.current_thread() is threading.main_thread())
            return real(*a, **k)
        return fn
    for name in names:
        monkeypatch.setattr(D, name, seen(name, getattr(D, name)))
    return where


def _pump(app, until, secs=60, what="the bar's worker never finished"):
    t = time.time()
    while not until():
        assert time.time() - t < secs, what
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()


# ---------------------------------------------------------------- R1: the lift and the put-back, off the window
def test_a_delete_s_lift_and_put_back_run_on_the_worker_with_the_bar_held(app, monkeypatch, tmp_path):
    """Delete lifted the steps (an undo of each, a whole-map step's whole map among them), replayed one, snapshotted
    the whole map for the step composed again and recorded it -- all on the window's thread, frozen for seconds per
    whole-map step (GUI audit :441). They run on the bar's worker, the bar holding the draft until the last one."""
    game, src, d = _three(tmp_path)
    where = _threads(monkeypatch, tmp_path)
    holds, run = [], Composes(d)
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=False)
    bar.select(0)
    bar.delete_btn.click()
    assert bar.holding() and holds[-1] is True                           # held from the click
    assert "Deleting step 1, forest one" in bar.status_lbl.text(), bar.status_lbl.text()
    assert not bar.undo_btn.isEnabled() and not bar.open_btn.isEnabled()
    _pump(app, lambda: not bar.holding())
    assert where.keys() >= {"begin_edit", "replay", "begin_step", "commit_step", "finish_edit"}, where
    assert not any(any(v) for v in where.values()), f"a draft call ran on the window's thread: {where}"
    h = D.history(d)
    assert [s["label"] for s in h["steps"]] == ["mountain two", "sink three"] and h["cursor"] == 2
    assert h["edit"] is None and len(run.argvs) == 1 and "world-fuse" in run.argvs[0]
    assert (d / T00).read_bytes() == (src / T00).read_bytes() and (d / T10).read_bytes() == b"sunk again"
    text = bar.status_lbl.text()
    assert "Deleted step 1, forest one" in text and "1 as they were, 1 composed again" in text, text
    assert holds[-1] is False


def test_an_edit_s_lift_runs_on_the_worker_and_its_card_opens_when_it_lands(app, monkeypatch, tmp_path):
    game, src, d = _three(tmp_path)
    where = _threads(monkeypatch, tmp_path)
    opened = []
    bar = _bar(game, src, tmp_path, Composes(d), on_edit=lambda row, label: opened.append((row, label)), sync=False)
    bar.select(0)
    bar.edit_btn.click()
    assert bar.holding() and not opened                                  # the card waits for the lift
    assert "Opening step 1, forest one" in bar.status_lbl.text(), bar.status_lbl.text()
    _pump(app, lambda: bool(opened))
    assert opened == [(FOREST, "forest one")] and where["begin_edit"] == [False]
    assert "Editing step 1, forest one" in bar.status_lbl.text() and bar.holding()
    _put(d, [(0, 0)], {T00: b"forest moved"}, {**FOREST, "center": [30.0, -30.0]}, "forest moved")   # its Accept
    where.clear()
    bar.edit_accepted()                                                  # the steps after it go back on top
    assert bar.holding()
    _pump(app, lambda: not bar.holding())
    assert not any(any(v) for v in where.values()), where
    h = D.history(d)
    assert [s["label"] for s in h["steps"]] == ["forest moved", "mountain two", "sink three"] and h["cursor"] == 3
    assert "Edited step 1: forest one is now forest moved" in bar.status_lbl.text(), bar.status_lbl.text()


def test_a_cancel_while_a_put_back_step_runs_waits_it_out_and_puts_the_draft_back(app, monkeypatch, tmp_path):
    """The bar's Cancel edit is up while the steps go back. Clicked while a step's snapshot ran on the worker, the
    cancel undid the edit under it, and the snapshot then left a pending step in the draft as it was put back. The
    cancel runs once that step ends (never by waiting for it on the window's thread: the next fence)."""
    game, src, d = _three(tmp_path)
    before = _tree(d)
    go, real = threading.Event(), D.begin_step
    started = threading.Event()

    def slow(*a, **k):
        if threading.current_thread() is not threading.main_thread():
            started.set()
            go.wait(30)                                                  # the whole-map snapshot, still running
        return real(*a, **k)
    run = Composes(d)
    bar = _bar(game, src, tmp_path, run, sync=False)
    bar.select(0)
    bar.delete_btn.click()
    monkeypatch.setattr(D, "begin_step", slow)
    _pump(app, lambda: started.is_set())
    assert not bar.cancel_btn.isHidden() and bar._steps.busy()
    threading.Timer(0.3, go.set).start()
    bar.cancel_btn.click()
    _pump(app, lambda: not bar._steps.busy())
    assert run.argvs == [], "the step began its world-fuse after the cancel"
    assert not (d / D.HISTORY_DIR / D._PENDING).exists(), "a pending step was left in the draft"
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["cursor"] == 3
    assert "Edit cancelled" in bar.status_lbl.text() and not bar.holding()


def test_a_refusal_on_the_worker_is_said_and_leaves_the_draft_as_it_was(app, monkeypatch, tmp_path):
    """A lift the draft refuses, and a put-back record the disk refuses, land on the window's thread as before: said,
    the bar let go, the draft exactly as it was."""
    game, src, d = _three(tmp_path)
    before, real_lift = _tree(d), D.begin_edit
    bar = _bar(game, src, tmp_path, Composes(d), sync=False)
    monkeypatch.setattr(D, "begin_edit", lambda *a, **k: (_ for _ in ()).throw(ValueError("the record is gone")))
    bar.select(0)
    bar.edit_btn.click()
    _pump(app, lambda: not bar.holding())
    assert "Not opened: the record is gone" in bar.status_lbl.text() and bar.status_lbl.property("state") == "error"
    monkeypatch.setattr(D, "begin_edit", real_lift)
    real_commit = D.commit_step

    def refused(*a, **k):
        if threading.current_thread() is not threading.main_thread() and a[2] == "sink three":
            raise PermissionError(5, "a handle is open")
        return real_commit(*a, **k)
    monkeypatch.setattr(D, "commit_step", refused)
    bar.select(0)
    bar.delete_btn.click()
    _pump(app, lambda: not bar.holding())
    text = bar.status_lbl.text()
    assert "Not deleted: sink three (a step after it) could not be put back on top" in text, text
    assert "a handle is open" in text and bar._edit is None
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["cursor"] == 3
    assert not (d / D.HISTORY_DIR / D._PENDING).exists()


class Refuses(Composes):
    """The put-back's world-fuse job refusing on the new ground, after a half write of the sink's block."""

    def start(self, argv, cwd, done):
        self.argvs.append([str(a) for a in argv])
        (self.d / T10).write_bytes(b"half written")
        done(1, "world-fuse: refused: the sink's island is gone")


def test_a_re_run_that_refuses_is_taken_back_on_the_worker(app, monkeypatch, tmp_path):
    """A step composed again that refuses on the new ground leaves a half write: its abort (a whole-map step's whole
    map put back) runs on the worker as the rest of the put-back does, then the edit is cancelled, said, the draft
    exactly as it was."""
    game, src, d = _three(tmp_path)
    before = _tree(d)
    where = _threads(monkeypatch, tmp_path)
    run = Refuses(d)
    bar = _bar(game, src, tmp_path, run, sync=False)
    bar.select(0)
    bar.delete_btn.click()
    _pump(app, lambda: not bar.holding())
    assert len(run.argvs) == 1, run.argvs
    assert where.get("abort_step") and not any(where["abort_step"]), \
        f"the refused re-run's abort ran on the window's thread: {where}"
    text = bar.status_lbl.text()
    assert "Not deleted: on the new ground, sink three (a step after it) refuses" in text, text
    assert "the sink's island is gone" in text and bar.status_lbl.property("state") == "error", text
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["cursor"] == 3
    assert not (d / D.HISTORY_DIR / D._PENDING).exists()


def test_cancel_edit_never_waits_on_the_window_s_thread_and_undoes_on_the_worker(app, monkeypatch, tmp_path):
    """Cancel edit clicked while a put-back step ran joined the worker on the window's thread (for up to two minutes;
    a whole-map snapshot is seconds), then ran draft.cancel_edit there too -- every step put back undone and the
    lifted ones redone, whole maps among them: the very freeze the lift's move to the worker ended. The click returns
    at once, the bar held and saying so, and the cancel runs on the worker when the running step ends."""
    game, src, d = _three(tmp_path)
    before = _tree(d)
    where = _threads(monkeypatch, tmp_path, names=("cancel_edit",))
    go, started, real = threading.Event(), threading.Event(), D.begin_step

    def slow(*a, **k):
        if threading.current_thread() is not threading.main_thread():
            started.set()
            go.wait(30)                                                  # a whole-map snapshot, still running
        return real(*a, **k)
    bar = _bar(game, src, tmp_path, Composes(d), sync=False)
    bar.select(0)
    bar.delete_btn.click()
    monkeypatch.setattr(D, "begin_step", slow)
    _pump(app, lambda: started.is_set())
    assert not bar.cancel_btn.isHidden()
    safety = threading.Timer(5.0, go.set)                               # (a cancel that joins returns when it fires)
    safety.start()
    t0 = time.time()
    try:
        bar.cancel_btn.click()
        took = time.time() - t0
        assert took < 1.0 and not go.is_set(), f"Cancel edit waited {took:.1f} s on the window's thread"
        assert bar.holding() and bar._steps.busy() and bar.cancel_btn.isHidden()   # (not asked twice)
        text = bar.status_lbl.text()
        assert "Cancelling the delete of step 1, forest one" in text, text
    finally:
        go.set()
        safety.cancel()
    _pump(app, lambda: not bar.holding())
    assert where.get("cancel_edit") == [False], f"draft.cancel_edit ran on the window's thread: {where}"
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["cursor"] == 3
    assert not (d / D.HISTORY_DIR / D._PENDING).exists()
    assert "Edit cancelled" in bar.status_lbl.text(), bar.status_lbl.text()


def test_a_cancel_asked_while_the_edit_closes_is_refused_and_the_close_lands(app, monkeypatch, tmp_path):
    """Once every step is back on top the edit closes on the worker (draft.finish_edit). A Cancel edit clicked then
    found the edit already closed in the draft: it said "No edit is open in the draft." while the delete had landed --
    and for a step taken out of the game, the promote back was dropped, the game left with only what the chain's
    revert left. The close is past cancelling: Cancel edit goes from the bar, a cancel asked anyway is refused in
    words, and the close lands as it is, its promote back with it."""
    game, src, d = _three(tmp_path)
    real, closed, go = D.finish_edit, threading.Event(), threading.Event()

    def slow_close(*a, **k):
        out = real(*a, **k)
        if threading.current_thread() is not threading.main_thread():
            closed.set()                                                 # the history written closed, the worker
            go.wait(30)                                                  # not done yet
        return out
    monkeypatch.setattr(D, "finish_edit", slow_close)
    bar = _bar(game, src, tmp_path, Composes(d), sync=False)
    promoted = []

    def repromote(dd, fence, note, state):                               # the chain's promote back, recorded (no
        promoted.append(fence)                                           # world-promote here)
        D.settle_promote(dd)
        bar._moved(note, state)
    monkeypatch.setattr(bar, "_repromote", repromote)
    bar.select(0)
    bar.delete_btn.click()
    bar._edit["fence"] = 2                                               # as for steps 1-2 taken out of the game
    D.owe_promote(d, 2)
    try:
        _pump(app, lambda: closed.is_set())
        assert bar.holding() and bar.cancel_btn.isHidden(), "Cancel edit is offered while the edit closes"
        assert "closing the edit" in bar.status_lbl.text(), bar.status_lbl.text()
        bar.cancel_edit()                                                # (the card's Cancel edit and Esc call it)
        text = bar.status_lbl.text()
        assert "Not cancelled" in text and "lands as it is" in text, text
    finally:
        go.set()
    _pump(app, lambda: not bar.holding() and not bar._steps.busy())
    h = D.history(d)
    assert [s["label"] for s in h["steps"]] == ["mountain two", "sink three"] and h["cursor"] == 2 and not h["edit"]
    text = bar.status_lbl.text()
    assert "Deleted step 1, forest one" in text and "No edit is open" not in text, text
    assert promoted == [1], "the promote back of the steps still in the game was dropped"


# ---------------------------------------------------------------- R2: Esc and Ctrl+Enter on the open card
def _key(app, w, key, ctrl=False):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.keyClick(w, key, Qt.KeyboardModifier.ControlModifier if ctrl else Qt.KeyboardModifier.NoModifier)
    app.processEvents()


def test_esc_closes_the_open_card_and_ctrl_enter_accepts_it(app, monkeypatch, tmp_path):
    """The recipe cards had no keys: Accept and Close (Cancel edit) were mouse-only (GUI audit :207). Ctrl+Enter is
    Accept and Esc is Close -- Cancel edit while the card edits a placed step -- with the focus anywhere in the tab,
    through the window's shortcut map; a key that cannot act says why, and with no card open Esc is not taken from the
    tab.

    What this proves offscreen: the keys fire with the focus on a widget INSIDE the tab (the card's own donor box).
    The 3D map's GL view does not exist here (``WorldView3DPanel`` refuses GL on the offscreen platform, so
    ``panel.view`` is None), so the keys with the focus on the map itself are an owner check in the real window: the
    view takes no ShortcutOverride (its ``keyPressEvent`` handles Home only), so the tab's shortcut should see them."""
    from PySide6.QtCore import Qt
    from .test_worldrecipe import _doc, _two_islands
    game = _two_islands(monkeypatch, tmp_path)
    doc, _run = _doc(app, game, tmp_path, tmp_path / "saved.toml")
    doc.set_view_mode("3d", sync=True)
    doc._stack.setCurrentWidget(doc._atlas_page)
    doc.show()
    doc.activateWindow()
    app.processEvents()
    assert doc.isActiveWindow()
    assert not any(sc.isEnabled() for sc in doc._card_keys)              # no card: Esc stays the tab's own
    forest = doc.open_forest(sync=True)
    forest.donor_box.setCurrentIndex(forest.donor_box.findData("15,15"))
    forest.place(26.0, -26.0, 3.2)
    forest._timer.stop()
    forest._check()
    assert forest.accept_btn.isEnabled(), forest.verdict_lbl.text()
    view = getattr(doc._view3d, "view", None)                            # (None offscreen: no GL here, so the
    target = view if view is not None else forest.donor_box              # card's own handle, a widget of the tab)
    target.setFocus()
    app.processEvents()
    assert doc.isAncestorOf(app.focusWidget()), app.focusWidget()       # (the shortcut map reads the focus)
    draft = tmp_path / "drafts" / "FF9CustomMap-world.draft"
    _key(app, target, Qt.Key.Key_Return, ctrl=True)                      # Ctrl+Enter: Accept
    assert D.history(draft)["cursor"] == 1, "Ctrl+Enter did not accept the card"
    assert not forest.isHidden()
    target.setFocus()
    _key(app, target, Qt.Key.Key_Enter, ctrl=True)                       # (the keypad's) with nothing placed: says why
    assert D.history(draft)["cursor"] == 1 and doc.key_said.startswith("Not accepted yet"), doc.key_said
    _key(app, target, Qt.Key.Key_Escape)                                 # Esc: Close
    assert forest.isHidden(), "Esc did not close the card"
    assert not any(sc.isEnabled() for sc in doc._card_keys)
    bar, whole = doc._recipe, _tree(draft)
    bar.select(0)
    bar.edit_btn.click()                                                 # the step's card, editing it
    assert forest.editing() and not forest.isHidden()
    forest.donor_box.setFocus()
    app.processEvents()
    assert doc.isAncestorOf(app.focusWidget()), app.focusWidget()
    _key(app, forest.donor_box, Qt.Key.Key_Escape)                       # Esc: Cancel edit
    assert forest.isHidden() and not forest.editing()
    assert D.history(draft)["edit"] is None and _tree(draft) == whole
    assert "Edit cancelled" in bar.status_lbl.text(), bar.status_lbl.text()
    doc.hide()


# ---------------------------------------------------------------- R3: another live Workspace's edit is its own
def _child_holds(d):
    """Another Workspace, in another process: a child python holding draft ``d``'s lock until it is killed."""
    pkg = Path(D.__file__).resolve().parents[2]
    code = ("import sys; from ff9mapkit.world import draft as D; h = D.take_hold(sys.argv[1]); "
            "print('held' if h else 'refused', flush=True); sys.stdin.read()")
    env = {**os.environ, "PYTHONPATH": str(pkg)}
    child = subprocess.Popen([sys.executable, "-c", code, str(d)], cwd=str(pkg), env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True)
    assert child.stdout.readline().strip() == "held"
    return child


def _kill(child):
    child.kill()
    child.wait(10)
    for f in (child.stdin, child.stdout):
        f.close()


def _soon(fn, secs=5.0):
    """``fn()`` once it is truthy: the OS lets a killed process's lock go "in time", not always at once."""
    t = time.time()
    while True:
        v = fn()
        if v or time.time() - t > secs:
            return v
        time.sleep(0.05)


def test_a_draft_s_hold_is_one_handle_s_and_goes_with_its_process(tmp_path):
    _game_, _src, d = _draft(tmp_path)
    h = D.take_hold(d)
    assert h is not None and D.hold_pid(d) == os.getpid()
    assert D.take_hold(d) is None                                        # another instance, this process: refused
    h.release()
    assert not D.hold_path(d).exists()
    h2 = D.take_hold(d)
    assert h2 is not None
    h2.release()
    child = _child_holds(d)
    try:
        assert D.take_hold(d) is None and D.hold_pid(d) == child.pid     # a live process holds it
    finally:
        _kill(child)
    h3 = _soon(lambda: D.take_hold(d))                                   # it died: the OS let its hold go
    assert h3 is not None
    h3.release()


def test_an_edit_another_live_workspace_holds_is_never_cancelled_under_it(app, tmp_path):
    """Two Workspaces on one draft, one mid-edit: the other's refresh cancelled the edit as one "this Workspace did
    not open" (GUI audit :100), undoing the first one's lifted steps under its open card. A live holder's edit is its
    own: the other bar stands aside -- it says so, its Undo and Edit wait at the call site, and it reads the draft
    again until the edit closes there. Only a dead owner's edit is cancelled."""
    game, src, d = _three(tmp_path)
    opened = []
    a = _bar(game, src, tmp_path, InProcess(), on_edit=lambda row, label: opened.append(label))
    a.select(1)
    a.edit_btn.click()                                                   # A's edit, open (A holds the draft)
    assert opened == ["mountain two"] and D.history(d)["edit"]
    b = _bar(game, src, tmp_path, InProcess())                           # B: another Workspace instance
    b.refresh()
    assert D.history(d)["edit"], "B cancelled the edit A holds open"
    assert b.stands_aside() and not b.holding()                          # (B holds nothing: its folder stays free)
    text = b.status_lbl.text()
    assert "Step 2, mountain two, is being edited in another Workspace" in text and "waits" in text, text
    assert not b.undo_btn.isEnabled() and b._poll.isActive()
    b.undo()                                                             # the call site refuses, not only the button
    assert "Not undone" in b.status_lbl.text() and D.history(d)["edit"]
    assert b.edit(0) is False and D.history(d)["edit"]["at"] == 1
    a.cancel_edit()                                                      # A closes its edit, there
    b.show()
    b._poll_foreign()                                                    # B's poll reads the draft again
    assert not b.stands_aside() and b.undo_btn.isEnabled()
    assert "let go of this draft" in b.status_lbl.text(), b.status_lbl.text()
    b.hide()
    a.select(1)
    a.edit_btn.click()                                                   # A opens it again ...
    assert D.history(d)["edit"]
    a._hold.release()                                                    # ... and dies: the OS lets its hold go
    b.refresh()
    h = D.history(d)
    assert h["edit"] is None and h["cursor"] == 3, "a dead owner's edit is still open"
    assert not b.stands_aside()


def test_an_edit_held_by_a_workspace_in_another_process_waits_for_it_and_its_death(app, tmp_path):
    game, src, d = _three(tmp_path)
    child = _child_holds(d)
    try:
        D.begin_edit(d, 1)                                               # its edit (as the child's bar opened it)
        bar = _bar(game, src, tmp_path, InProcess())
        assert D.history(d)["edit"] and bar.stands_aside()
        assert f"another Workspace (process {child.pid})" in bar.status_lbl.text(), bar.status_lbl.text()
    finally:
        _kill(child)
    _soon(lambda: bar.refresh() or not bar.stands_aside())               # it died with the edit open: cancelled
    h = D.history(d)
    assert h["edit"] is None and h["cursor"] == 3 and not bar.stands_aside()


def test_settle_never_cancels_or_promotes_for_a_live_workspace(app, tmp_path):
    """settle() is the refresh's twin for an in-game step: it closed the open edit and promoted the game's steps
    back, as for a Workspace that died -- under a live one's chain."""
    game, src, d = _three(tmp_path)
    other = D.take_hold(d)                                               # another live Workspace, mid-chain
    try:
        D.begin_edit(d, 1)
        D.owe_promote(d, 1)
        bar = _bar(game, src, tmp_path, InProcess())
        bar.settle()
        assert D.history(d)["edit"] and D.promote_owed(d) == 1, "settle closed a live Workspace's edit"
        assert bar.stands_aside() and not bar.holding()
    finally:
        other.release()
    bar.settle()                                                         # it died: put right, as before
    assert D.history(d)["edit"] is None


def test_the_tab_s_cards_wait_while_another_workspace_holds_the_draft(app, tmp_path, monkeypatch):
    """A card's Accept begins its step by aborting the draft's pending one -- the other Workspace's put-back step --
    so while the bar stands aside no card opens; the folder box stays free (this tab holds nothing)."""
    from ff9mapkit.workspace import worldscan
    from ff9mapkit.workspace.worlddoc import WorldDoc
    monkeypatch.setattr(worldscan, "stock_context", lambda game, **_k: None)   # (no stock read, no cache written)
    game, src, d = _three(tmp_path)
    other = D.take_hold(d)
    try:
        D.begin_edit(d, 1)
        doc = WorldDoc(PAL, game_path_fn=lambda explicit=None: game, drafts_root=tmp_path / "drafts",
                       recipe_runner=InProcess())
        doc.refresh(sync=True, folder=(src, 1))
        doc.set_view_mode("3d", sync=True)
        assert doc._recipe.stands_aside() and D.history(d)["edit"]
        assert not doc.tools_btn.isEnabled() and doc.open_forest(sync=True) is None
        assert doc.folder_box.isEnabled()
        D.cancel_edit(d)                                                 # the other Workspace closes its edit
    finally:
        other.release()
    doc._recipe.refresh()
    assert not doc._recipe.stands_aside() and doc.tools_btn.isEnabled() and not doc._aside()


def test_undo_and_redo_ask_the_hold_at_the_call_site_not_the_last_read(app, tmp_path):
    """A bar that read the draft before another live Workspace opened its edit still undid and redid under that open
    edit -- by the button and by Ctrl+Z -- because the call site read the bar's last refresh, and the edit's Cancel
    then reversed the undo unsaid. Both begin by aborting the draft's pending step: the other Workspace's put-back
    step, half written. Undo and Redo ask the draft's hold at the write."""
    game, src, d = _three(tmp_path)
    D.undo(d)                                                            # a step to redo, too
    a = _bar(game, src, tmp_path, InProcess(), on_edit=lambda row, label: None)
    b = _bar(game, src, tmp_path, InProcess())
    for act, what in ((b.undo_btn.click, "Not undone"), (b.key_undo, "Not undone"),
                      (b.redo_btn.click, "Not redone"), (b.key_redo, "Not redone")):
        b.refresh()                                                      # B reads the draft idle ...
        assert b.undo_btn.isEnabled() and b.redo_btn.isEnabled() and not b.stands_aside()
        a.select(1)
        a.edit_btn.click()                                               # ... then A opens its edit,
        D.begin_step(d, [(1, 0)])                                        # its put-back step half written
        (d / T10).write_bytes(b"A's put-back, half written")
        h0, tree0 = D.history(d), _tree(d)
        assert h0["edit"] and h0["cursor"] == 1
        act()
        assert D.history(d) == h0 and _tree(d) == tree0, f"{what}: B wrote under A's open edit"
        assert (d / D.HISTORY_DIR / D._PENDING).exists(), f"{what}: B aborted A's pending step"
        text = b.status_lbl.text()
        assert text.startswith(f"{what}: another Workspace") and "holds this draft" in text, text
        a.cancel_edit()
        h = D.history(d)
        assert h["edit"] is None and h["cursor"] == 2 and len(h["steps"]) == 3


def test_a_bar_hidden_when_its_poll_fires_reads_the_draft_once_shown(app, tmp_path):
    """The stand-aside poll stopped for good when it fired while the bar was hidden (another tab up): shown again, the
    bar kept standing aside -- Undo, Open and the Edit-the-map menu greyed, its line saying the draft is read again
    every few seconds -- until some other action refreshed it. The poll stays armed while hidden and reads once up."""
    game, src, d = _three(tmp_path)
    a = _bar(game, src, tmp_path, InProcess(), on_edit=lambda row, label: None)
    a.select(1)
    a.edit_btn.click()
    b = _bar(game, src, tmp_path, InProcess())
    b._poll.stop()
    b._poll.setInterval(50)
    b.refresh()
    assert b.stands_aside() and b._poll.isActive() and not b.isVisible()
    t = time.time()
    while time.time() - t < 0.4:                                         # the poll fires, hidden, several times
        app.processEvents()
        time.sleep(0.01)
    assert b.stands_aside() and b._poll.isActive(), "the poll stopped while the bar was hidden"
    a.cancel_edit()                                                      # A closes its edit, there
    b.show()
    try:
        _pump(app, lambda: not b.stands_aside(), secs=5, what="shown again, the bar never read the draft")
        assert b.undo_btn.isEnabled() and "let go of this draft" in b.status_lbl.text(), b.status_lbl.text()
    finally:
        b.hide()


# ---- a card of a Workspace (B) on a real three-island install, against another Workspace's hold on its draft
def _checked(card, x, z):
    card.place(x, z, 3.2)
    card._timer.stop()
    card._check()
    assert card.accept_btn.isEnabled(), card.verdict_lbl.text()


def _doc_with_a_forest(app, monkeypatch, tmp_path):
    """Workspace B's World tab whose draft holds one accepted forest, its card still open."""
    from .test_worldedit import _three_islands
    from .test_worldrecipe import _doc
    game = _three_islands(monkeypatch, tmp_path)
    doc, _run = _doc(app, game, tmp_path, tmp_path / "saved.toml")
    doc.set_view_mode("3d", sync=True)
    forest = doc.open_forest(sync=True)
    forest.donor_box.setCurrentIndex(forest.donor_box.findData("15,15"))
    _checked(forest, 26.0, -26.0)
    forest.accept_btn.click()
    draft = tmp_path / "drafts" / "FF9CustomMap-world.draft"
    assert D.history(draft)["cursor"] == 1 and not forest.isHidden()
    return game, doc, forest, draft


def test_a_card_open_before_another_workspace_s_edit_never_writes_into_it(app, monkeypatch, tmp_path):
    """B's card was open (idle) when another Workspace opened an edit of the same draft. Its Accept wrote into that
    open edit -- nothing asked at the write, and B stood aside only after -- and the other Workspace's Cancel edit then
    undid the step B had said went in. Accept, Promote, Revert promote and Discard ask the draft's hold at the write:
    refused, said, nothing written; once the other lets go, Accept writes."""
    game, doc, forest, draft = _doc_with_a_forest(app, monkeypatch, tmp_path)
    forest._ask = lambda title, text: True
    _checked(forest, 410.0, -26.0)
    other = D.take_hold(draft)                                           # another live Workspace: its edit opens
    try:
        D.begin_edit(draft, 0)
        assert not doc._recipe.stands_aside() and forest.accept_btn.isEnabled()   # (B has not read it since)
        h0, tree0 = D.history(draft), _tree(draft)
        forest.accept_btn.click()
        assert D.history(draft) == h0 and _tree(draft) == tree0, "the card wrote into another Workspace's open edit"
        said = forest.verdict_lbl.text()
        assert said.startswith("Not written: another Workspace") and "holds this draft" in said, said
        assert forest.verdict_lbl.property("state") == "error"
        for act, what in ((forest._promote, "Not promoted"), (forest._revert, "Not reverted"),
                          (forest._discard, "Not discarded")):
            act()
            said = forest.verdict_lbl.text()
            assert said.startswith(f"{what}: another Workspace") and "holds this draft" in said, said
            assert D.is_draft(draft) and D.history(draft) == h0 and _tree(draft) == tree0
        D.cancel_edit(draft)                                             # the other closes its edit, there
    finally:
        other.release()
    assert forest.accept_btn.isEnabled(), forest.verdict_lbl.text()
    forest.accept_btn.click()
    h = D.history(draft)
    assert h["cursor"] == 2 and h["edit"] is None, h


def test_an_idle_card_is_put_away_once_the_bar_stands_aside(app, monkeypatch, tmp_path):
    """While another live Workspace holds the draft's edit, a card already open in this tab is put away as the bar
    stands aside, and the Edit-the-map menu waits (the 'or aside' of the tab's locks was unfenced)."""
    game, doc, forest, draft = _doc_with_a_forest(app, monkeypatch, tmp_path)
    other = D.take_hold(draft)
    try:
        D.begin_edit(draft, 0)
        doc._recipe.refresh()
        assert doc._recipe.stands_aside()
        assert forest.isHidden(), "an idle card stayed open while another Workspace's edit held the draft"
        assert not doc.tools_btn.isEnabled() and doc.open_forest(sync=True) is None
        D.cancel_edit(draft)
    finally:
        other.release()
    doc._recipe.refresh()
    assert not doc._recipe.stands_aside() and doc.tools_btn.isEnabled()


class _HeldJob:
    """A card's runner holding its job until :meth:`finish`, which ends it as a job that died (no verdict)."""

    def __init__(self):
        self.done, self.argvs = None, []

    def start(self, argv, cwd, done):
        self.argvs.append([str(a) for a in argv])
        self.done = done

    def busy(self):
        return self.done is not None

    def wait(self, msecs=-1):
        self.finish()
        return True

    def finish(self):
        done, self.done = self.done, None
        done(1, "the job died")

    def kill(self):
        self.done = None


def test_a_card_s_write_holds_the_draft_until_it_ends(app, monkeypatch, tmp_path):
    """A card's write held nothing: an Edit begun in another Workspace while the Accept ran aborted the Accept's
    pending step under it. The card holds the draft from its write's start to its end -- another Workspace's Edit is
    refused meanwhile -- and lets it go when the write ends, even one that ends refused (no draft-moved pass then)."""
    game, doc, forest, draft = _doc_with_a_forest(app, monkeypatch, tmp_path)
    _checked(forest, 410.0, -26.0)
    forest._runner = held = _HeldJob()
    forest.accept_btn.click()
    assert forest.writing() and held.busy()
    assert D.take_hold(draft) is None, "the card's Accept runs and the draft is not held"
    a = _bar(game, game / "FF9CustomMap-world", tmp_path, InProcess(), on_edit=lambda row, label: None)
    a.select(0)
    a.edit_btn.click()
    said = a.status_lbl.text()
    assert said.startswith("Not opened: another Workspace") and D.history(draft)["edit"] is None, said
    held.finish()                                                        # the Accept ends (it died: refused)
    assert not forest.writing() and D.history(draft)["cursor"] == 1
    h = D.take_hold(draft)
    assert h is not None, "the card's hold outlived its write"
    h.release()
    a.select(0)
    a.edit_btn.click()
    assert D.history(draft)["edit"], a.status_lbl.text()                # A may edit now
    a.cancel_edit()
    assert D.history(draft)["edit"] is None

"""GUI-audit fences for the World tab's story card, the carry cards' background reads and the recipe bar's edit hold.

* ``worldstory``: the Flags... menu is read again on every click (a flag a field deployed since shows), and Show
  before / Show after survive a job that ends while the tab is hidden.
* ``worldforest``: a draft-line read that lands after a newer one is dropped (refresh twice quickly).
* ``worldrecipe`` + ``world.draft``: an open edit records its owner's pid, and the bar never auto-cancels an edit
  another running Workspace holds -- only its own, a dead process's, or an older kit's.

Offscreen Qt; every path under tmp_path; the install guard (``_pin``) closes every fall-through to the real game."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ff9mapkit.world import draft as D  # noqa: E402

from .test_worldcoast import _pin  # noqa: E402,F401  (autouse: never the real install)


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _rows(*bits):
    return [{"folder": "FF9CustomMap", "kind": "field", "name": "CAVE", "field": 4011, "path": "c", "error": None,
             "writes": [{"bit": b, "value": 1, "entry": 0, "tag": 0} for b in bits]}]


# ---------------------------------------------------------------- worldstory: the Flags... menu
def test_the_flags_menu_is_read_again_on_every_click(app, tmp_path):
    """Kept for the session, a flag a field deployed after the first click never showed. Each click scans again (the
    scan's own disk cache keeps an unchanged install cheap), and the menu is built from the new read."""
    from .test_worldforest import Scripted
    from .test_worldstory import _answer, _card
    scans = [_rows(9531), _rows(9531, 9600)]              # between the clicks, a field that sets 9600 was deployed
    seen = []

    def scan(game):
        seen.append(str(game))
        return scans[min(len(seen), len(scans)) - 1]
    tool, _p = _card(app, tmp_path, Scripted(_answer), flag_scan=scan)
    tool.flags_btn.click()
    assert [a.text() for a in tool.flag_submenus["field 4011 (CAVE)"].actions()] == ["9531"]
    tool.flags_btn.click()
    assert len(seen) == 2
    assert [a.text() for a in tool.flag_submenus["field 4011 (CAVE)"].actions()] == ["9531", "9600"]
    assert tool.flags_btn.isEnabled() and tool.flags_btn.text() == "Flags…"


# ---------------------------------------------------------------- worldstory: Show before / after on a hidden tab
def test_show_before_and_after_survive_a_job_ending_on_a_hidden_tab(app, tmp_path):
    """isVisible() reads the ancestors: an Accept that ended while the World tab was hidden judged Show in game
    invisible, hid Show before / after AND Show in game, and nothing showed them again when the tab came back."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget

    from .test_worldforest import Scripted
    from .test_worldstory import _answer, _card, _check
    tool, _p = _card(app, tmp_path, Scripted(_answer), on_reload=lambda *a, **k: None)
    host = QWidget()                                      # the tab page the card lives on
    QVBoxLayout(host).addWidget(tool)
    tool.show()
    host.show()
    tool.place(396.0, -478.0, 5.0)
    _check(tool)
    host.hide()                                           # the user switches tab while the Accept runs
    assert not tool.isHidden() and not tool.isVisible()
    tool._accept()
    host.show()
    assert tool.show_before_btn.isVisible() and tool.show_after_btn.isVisible()
    assert not tool.show_btn.isVisible()                  # a flag: the two stand in for Show in game
    host.deleteLater()


# ---------------------------------------------------------------- worldforest: the draft line's reads in order
def test_an_older_draft_read_landing_late_is_dropped(app, tmp_path):
    """Two refreshes in a row start two draft reads on workers; the first can land last. Its counts were the draft
    BEFORE the second refresh, and it overwrote the line and the Promote button's state."""
    from .test_worldforest import _tool
    tool, _p, _c = _tool(app, tmp_path)
    d = D.ensure_draft(tool.source(), game=tmp_path / "game", root=tmp_path / "drafts")
    assert tool.draft() == d
    held, real = [], tool._bg

    def hold(what, fn):                                   # the threaded lane, its order chosen by the test
        if what != "draftinfo":
            return real(what, fn)
        tool._serial += 1
        held.append(tool._serial)
    tool._bg = hold
    tool._refresh_draft_label()
    tool._refresh_draft_label()
    first, second = held
    tool._on_bg("draftinfo", second, (d, {(0, 0), (1, 0)}, [], None), None)
    assert tool._draft_state[0] == 2 and "2 blocks edited" in tool.draft_lbl.text()
    tool._on_bg("draftinfo", first, (d, {(0, 0)}, [], None), None)      # the older read lands last
    assert tool._draft_state[0] == 2 and "2 blocks edited" in tool.draft_lbl.text()


# ---------------------------------------------------------------- worldrecipe: whose open edit it is
def _history_pid(d, pid):
    p = d / D.HISTORY
    h = json.loads(p.read_text(encoding="utf-8"))
    h["edit"]["pid"] = pid
    p.write_text(json.dumps(h, indent=1), encoding="utf-8")


def _bar(tmp_path, src):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    return RecipeBar(pick_palette("dark"), game_fn=lambda: tmp_path / "game", source_fn=lambda: src,
                     on_changed=lambda d: None, drafts_root=tmp_path / "drafts", sync=True)


def test_the_bar_never_cancels_an_edit_another_running_workspace_holds(app, tmp_path, monkeypatch):
    """The bar's refresh cancelled any open edit it had not opened itself (meant for a Workspace that closed
    mid-edit) -- so a second Workspace on the same draft cancelled the first one's edit from under it. The edit now
    records its owner's pid: another RUNNING process's edit is waited for, a dead one's is settled as before."""
    from .test_worldedit import _draft, _three
    _g, src, d = _draft(tmp_path)
    _three(d)
    e = D.begin_edit(d, 1)
    assert e["pid"] == os.getpid()
    _history_pid(d, 424242)                               # the edit is another Workspace's
    monkeypatch.setattr(D, "_pid_alive", lambda pid: True)
    bar = _bar(tmp_path, src)                             # its ctor refreshes
    assert D.history(d)["edit"] is not None              # left open: not this Workspace's to cancel
    assert "Another Workspace (process 424242)" in bar.status_lbl.text()
    assert not bar.undo_btn.isEnabled() and not bar.open_btn.isEnabled() and not bar.redo_btn.isEnabled()
    monkeypatch.setattr(D, "_pid_alive", lambda pid: False)   # that Workspace died with the edit open
    bar.refresh()
    assert D.history(d)["edit"] is None and D.history(d)["cursor"] == 3
    assert "Another Workspace" not in bar.status_lbl.text()


def test_the_bar_still_settles_its_own_and_an_older_kit_s_edit(app, tmp_path, monkeypatch):
    from .test_worldedit import _draft, _three
    monkeypatch.setattr(D, "_pid_alive", lambda pid: True)    # (own pid: never asked)
    _g, src, d = _draft(tmp_path)
    _three(d)
    D.begin_edit(d, 0)                                    # this process's, its bar gone (the Workspace closed mid-edit)
    _bar(tmp_path, src)
    assert D.history(d)["edit"] is None
    D.begin_edit(d, 0)
    p = d / D.HISTORY
    h = json.loads(p.read_text(encoding="utf-8"))
    del h["edit"]["pid"]                                  # an older kit's record: no owner named
    p.write_text(json.dumps(h, indent=1), encoding="utf-8")
    _bar(tmp_path, src)
    assert D.history(d)["edit"] is None


def test_edit_held_elsewhere_asks_the_os_whether_the_owner_runs(tmp_path):
    """The liveness probe for real: a running child holds it, an exited child does not, this process never does
    (and it never signals: os.kill(pid, 0) TERMINATES a process on Windows)."""
    assert D.edit_held_elsewhere({"pid": os.getpid()}) is None
    assert D.edit_held_elsewhere({}) is None and D.edit_held_elsewhere(None) is None
    assert D.edit_held_elsewhere({"pid": True}) is None and D.edit_held_elsewhere({"pid": "12"}) is None
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert D.edit_held_elsewhere({"pid": child.pid}) == child.pid
    finally:
        child.kill()
        child.wait()
    assert child.poll() is not None
    done = subprocess.Popen([sys.executable, "-c", "pass"])
    done.wait()
    assert D.edit_held_elsewhere({"pid": done.pid}) is None

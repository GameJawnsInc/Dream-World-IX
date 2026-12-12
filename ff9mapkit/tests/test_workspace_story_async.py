"""GUI-audit fences for the World tab's story card and the carry cards' background reads.

* ``worldstory``: the Flags... menu is read again on every click (a flag a field deployed since shows), and Show
  before / Show after survive a job that ends while the tab is hidden.
* ``worldforest``: a draft-line read that lands after a newer one is dropped (refresh twice quickly).

Offscreen Qt; every path under tmp_path; the install guard (``_pin``) closes every fall-through to the real game."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ff9mapkit.world import draft as D  # noqa: E402

from .test_worldcoast import _pin  # noqa: E402,F401  (autouse: never the real install)


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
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

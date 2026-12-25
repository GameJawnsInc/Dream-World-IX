"""Shell chrome fences, batch 8 (GUI audit, the shell_chrome lane): Home's Recent list, Home under a live
restyle, the drift chip's reads and errors, and the toolbar's overflow.

* H1 -- each Home show stat'ed every Recent path on the GUI thread, up to TWICE (the lede's history rung, then
  the Recent rows), so one project on an offline NAS froze the window on every visit to Home. Each path Home
  can show is now stat'ed on a worker thread, never twice at once; a row whose answer has not landed shows as
  checking (an hourglass in the type icon's slot, named for a screen reader) and NOTHING on Home opens it
  until the answer lands (the lede's Open is disabled, the row's name is not a link) -- a landed "there" opens
  without another stat; a path whose answer is "missing" drops out when it lands; a superseded show's late
  "missing" never knocks a row off the newer show's page; and the answer comes back under the very string the
  row asked with, a path that is not valid UTF-16 included.
* H2 -- Home bakes the palette and the text dial into what it builds (the Recent rows' icon and muted ink, the
  setup banner's warning ink, the get-started step numbers' inline size), so a live theme or text-size change
  left Home in the old palette and size until the user left it and came back. A theme, text-size or density
  change re-renders Home when it is the tab on screen -- from the answers in hand, never a re-stat.
* H3 -- the drift chip re-parsed every unopened campaign member from disk on every typing pause, and hid
  every error: an unreadable member silently, a failure of the whole comparison behind a hidden chip. The
  live count reads unopened members through ``tomlcache.load_toml``; both failures are logged AND said on the
  status bar, once each per project (the log alone reaches nobody under pythonw), and the chip's tooltip
  names a member left out of its count for as long as it is.
* H4 -- at 150% text in a 1280px window, Info Hub, Search and Settings folded into the toolbar's overflow
  door, whose chevron painted about 2x3px. Search and the gear now ride a second toolbar as ONE item (a bar
  always shows its first item), on the same line, right of the main bar, even after an old one-bar layout
  is restored; the gear keeps its toolbar look there (its glyph unscaled, auto-raise, the pill's height); the
  pair's floor costs the line no more than the one-bar layout did (at 1280px / 100% nothing folds); the
  door's padding is zeroed, so its chevron paints at the icon's own size; and the strip's right-click offers
  no blank row that hides a bar.

Offscreen. Nothing here claims a px width from a font: the colour fences read hex and pixels (font-
independent), the step-number fence compares the label's pixel size with ``style.type_px`` (a px number, not
a measurement of text), the gear fence compares live widgets with each other, the chevron fence compares the
door's painted ink with the same icon rendered on its own, and the fold fence asserts visibility under a
squeeze that is checked to be real (the main bar's door is showing). Offscreen the squeeze is the window's
FLOOR, where the stubbed fonts make the main bar wider than the window; the real one (1280px at 125/150%) was
checked natively with ``tools/gui_snap.py``. Nothing reads the developer's machine: every install lookup
answers "no game" (``_no_real_install``), the prefs store is the root conftest's per-test pin, the Recent paths
are tmp files, the stat seam is the shell module's own ``Path`` name swapped for a recording subclass, and no
prompt is opened.
"""
from __future__ import annotations

import logging
import os
import threading
import time
import tomllib
from pathlib import Path
from types import MethodType, SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QEvent, Qt, qInstallMessageHandler   # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter                               # noqa: E402
from PySide6.QtWidgets import (QApplication, QLabel, QMainWindow, QPushButton,   # noqa: E402
                               QStyleOptionToolButton, QToolBar, QToolButton, QWidget)

from ff9mapkit import config, prefs                                              # noqa: E402
from ff9mapkit.editor.theme import derive, pick_palette                          # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, icons, shell                     # noqa: E402
from ff9mapkit.workspace.style import type_px                                    # noqa: E402

_MAIN = threading.get_ident()
_CHECKING = "Checking that this file is still there…"     # what an unchecked row says to a screen reader


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup answers "no game", as on a machine without FF9 (the shape of
    tests/test_worldforest.py's pin)."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    # ...and the deploy state a Workspace reads while it builds (test_workspace_console_b8's pin): the mod-folder
    # probe answers "no game", the deploy target the stock folder, and the revert cache the Build tab's ledger
    # scans is a tmp folder -- never the MAIN repo's tools/scroll_out
    from ff9mapkit.editor import jobs
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return scroll


def test_no_test_here_finds_the_real_install():
    with pytest.raises(config.ConfigError):
        config.find_game_path()


@pytest.fixture(autouse=True)
def _teardown(qt_drain):
    """THE GC-CHILD LAW's teardown half: every window built here is parked by qt_drain, never left to a GC pass.
    The text dial is module-global in forms_qt, so it goes back to 100 for whoever runs next."""
    yield
    forms_qt.set_text_scale(100)
    qt_drain()


@pytest.fixture
def win(app):
    anim.set_enabled(False)
    pal = pick_palette("dark")
    shell._apply_app_theme(app, pal)        # the production style: Fusion + the overflow door's extent
    w = shell.Workspace(pal)
    w.resize(1280, 850)
    w.show()
    _pump(app)
    yield w
    w.close()


def _pump(app, n=4):
    """processEvents does NOT deliver DeferredDelete (only a running loop does), so a rebuilt row's old widgets
    would linger as children and be counted (gui_snap._settle's lesson): flush them, as the real loop does."""
    for _ in range(n):
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()


def _pump_until(app, cond, secs=5.0):
    end = time.monotonic() + secs
    while time.monotonic() < end:
        _pump(app, 1)
        if cond():
            return True
        time.sleep(0.01)
    return cond()


# ------------------------------------------------------------------------------------------ H1: the stat seam
class _StatSpy:
    """Records every ``exists()`` on a Recent path: which path, on which thread. A call OFF the GUI thread can
    be scripted to wait for a gate and answer a fixed value; a GUI-thread call never waits (if the code under
    test stats there, the fence must FAIL on the record, not hang on the gate)."""

    def __init__(self, watched):
        self.watched = {str(p) for p in watched}
        self.calls = []                    # (path, thread ident)
        self.script = {}                   # path -> [(gate Event, answer)], popped per worker call
        self.lock = threading.Lock()

    def path_class(self):
        spy = self

        class _SpyPath(type(Path(""))):
            def exists(self, *a, **k):
                key = str(self)
                if key in spy.watched:
                    with spy.lock:
                        spy.calls.append((key, threading.get_ident()))
                        todo = spy.script.get(key) if threading.get_ident() != _MAIN else None
                        step = todo.pop(0) if todo else None
                    if step is not None:
                        gate, answer = step
                        gate.wait(10)
                        return answer
                return super().exists(*a, **k)
        return _SpyPath

    def on_gui(self):
        return [p for p, t in self.calls if t == _MAIN]

    def count(self, path):
        return sum(1 for p, _t in self.calls if p == str(path))


def _open_gate():
    gate = threading.Event()
    gate.set()
    return gate


def _recent_files(tmp_path, *names):
    """Real files on a tmp disk, recorded in the (pinned, per-test) prefs store, oldest first so the
    first name ends up most recent. Returns the paths as prefs stores them."""
    for n in reversed(names):
        p = tmp_path / n / "campaign.toml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("", encoding="utf-8")
        prefs.add_recent("campaign", p)
    return [e["path"] for e in prefs.recent()]


def _recent_labels(w):
    """The Recent rows' label QLabels, keyed by the path in their tooltip (the row's own identity)."""
    return {lab.toolTip(): lab for lab in w._recent_box.findChildren(QLabel) if lab.toolTip() in
            {e["path"] for e in prefs.recent()}}


def _recent_icons(w):
    """The Recent rows' 18px icon slots, in row order."""
    return [lab for lab in w._recent_box.findChildren(QLabel)
            if lab.pixmap() is not None and not lab.pixmap().isNull()]


def _checking(w, path):
    lab = _recent_labels(w).get(str(path))
    return lab is not None and lab.accessibleDescription() == _CHECKING


def _settled(w, path):
    """Listed, and its answer is in (the row is no longer checking)."""
    lab = _recent_labels(w).get(str(path))
    return lab is not None and lab.accessibleDescription() != _CHECKING


def test_a_home_show_stats_each_recent_path_once_and_never_on_the_window_thread(win, app, tmp_path,
                                                                                monkeypatch):
    """THE FREEZE: an offline share in Recent held the GUI thread for as long as Windows retried it, twice per
    Home show. The spy is the shell module's own ``Path`` name, so every stat Home makes is seen, on any thread."""
    paths = _recent_files(tmp_path, "alpha", "beta", "gamma")
    spy = _StatSpy(paths)
    monkeypatch.setattr(shell, "Path", spy.path_class())
    rebuilt_on = []                                       # which thread each answer's rebuild ran on
    real_rebuild = win._refresh_recent
    monkeypatch.setattr(win, "_refresh_recent", lambda: (rebuilt_on.append(threading.get_ident()),
                                                          real_rebuild()))
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    assert _pump_until(app, lambda: all(spy.count(p) for p in paths)), "a Recent path was never asked about"
    assert spy.on_gui() == [], f"Home stat'ed {spy.on_gui()} on the GUI thread -- a dead share freezes the window"
    assert _pump_until(app, lambda: not any(_checking(win, p) for p in paths)), "the answers never landed"
    assert {p: spy.count(p) for p in paths} == {p: 1 for p in paths}, "one stat per path per show, not two"
    assert len(rebuilt_on) >= 1 + len(paths) and set(rebuilt_on) == {_MAIN}, \
        "an answer rebuilt the Recent rows off the GUI thread (only the GUI thread may touch widgets)"


def test_a_row_whose_answer_has_not_landed_shows_as_checking(win, app, tmp_path, monkeypatch):
    """While a path's answer is out, its row is CHECKING -- an hourglass in the type icon's slot, said to a screen
    reader -- and the lede still names it as the most recent. When the answers land, a present path shows its
    type icon and a missing one drops out of Recent and out of the lede."""
    gone, kept = _recent_files(tmp_path, "gone", "kept")
    spy = _StatSpy([gone, kept])
    g_gone, g_kept = threading.Event(), threading.Event()
    spy.script = {gone: [(g_gone, False)], kept: [(g_kept, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()
        _pump(app)
        assert _checking(win, gone) and _checking(win, kept), "a row whose stat has not landed must say so"
        hourglass = icons.pixmap("hourglass", win.pal["muted"], 14).toImage()
        assert [ic.pixmap().toImage() == hourglass for ic in _recent_icons(win)] == [True, True], \
            "the unchecked rows wear the muted hourglass in the type icon's slot"
        assert win._lede_title.text() == "Pick up gone", "an unchecked path is still the most recent one"
        g_kept.set()
        assert _pump_until(app, lambda: not _checking(win, kept)), "the landed answer never reached its row"
        assert _checking(win, gone), "one answer landing does not settle the other row"
        g_gone.set()
        assert _pump_until(app, lambda: str(gone) not in _recent_labels(win)), "a missing path stays listed"
    finally:
        g_gone.set()
        g_kept.set()
    # the accent's TEXT rung: the raw accent read under the 3.0 non-text floor on nord (K6)
    accent = icons.pixmap("campaign", derive(dict(win.pal))["accent_text"], 14).toImage()
    assert [ic.pixmap().toImage() == accent for ic in _recent_icons(win)] == [True], \
        "the present path wears its type icon again"
    assert win._lede_title.text() == "Pick up kept", "the lede moves past a path that turned out missing"
    assert {e["path"] for e in prefs.recent()} == {gone, kept}, "a missing path is display-filtered, never pruned"


def test_nothing_on_home_opens_a_path_before_its_answer_lands_and_no_click_stats(win, app, tmp_path,
                                                                                 monkeypatch):
    """THE FREEZE, MOVED: with the answer out, the lede offered the path on the page's one accent button and the
    row's name stayed a link -- and a click ran _open_recent's own stat, on the GUI thread, for as long as the
    dead share held it. While the answer is out the lede's Open is DISABLED (and says why to a screen reader)
    and the name is plain text; once a "there" lands, both open the path WITHOUT stat'ing it again."""
    (path,) = _recent_files(tmp_path, "nas")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = []
    monkeypatch.setattr(win, "open_campaign", lambda p, **_k: opened.append(str(p)) or True)
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()
        _pump(app)
        assert win._lede_title.text() == "Pick up nas", "premise: the lede names the most recent path"
        assert not win._lede_btn.isEnabled(), "the lede offers a path whose answer is still out"
        assert win._lede_btn.accessibleDescription() == _CHECKING, "a disabled Open must say why"
        win._lede_btn.click()
        lab = _recent_labels(win)[str(path)]
        assert "<a " not in lab.text().lower(), "a row still being checked is a live link"
        lab.linkActivated.emit("open")
        _pump(app)
        assert spy.on_gui() == [], f"a click stat'ed {spy.on_gui()} on the GUI thread -- a dead share freezes"
        assert opened == [], "Home opened a path before its answer landed"
        gate.set()
        assert _pump_until(app, lambda: _settled(win, path)), "the answer never landed"
    finally:
        gate.set()
    assert win._lede_btn.isEnabled() and win._lede_btn.accessibleDescription() == ""
    win._lede_btn.click()
    lab = _recent_labels(win)[str(path)]
    assert "<a " in lab.text().lower(), "a path whose answer is in is a link again"
    lab.linkActivated.emit("open")
    _pump(app)
    assert opened == [str(path), str(path)], "the lede and the row open the path once its answer is in"
    assert spy.on_gui() == [], f"a click re-stat'ed {spy.on_gui()} on the GUI thread instead of using the answer"


def test_a_late_missing_from_a_superseded_show_never_knocks_off_a_row(win, app, tmp_path, monkeypatch):
    """Show 1 asks about a path; before it answers, Home is shown again (show 2), which does NOT ask again while
    the question is out. Show 1's answer then lands: "missing", for a superseded show. It must not knock the row
    off the page show 2 drew (the share that timed out may be back) -- the path is asked again, for show 2.
    DETERMINISTIC: that second question is made by the GUI thread only AFTER it has judged the late answer, so
    waiting for it is waiting for the judgement -- no sleep, no race."""
    (path,) = _recent_files(tmp_path, "slow")
    spy = _StatSpy([path])
    late, fresh = threading.Event(), threading.Event()
    spy.script = {path: [(late, False), (fresh, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()                          # show 1: its worker takes the `late` step
        assert _pump_until(app, lambda: spy.count(path) == 1)
        win._refresh_home_status()                          # show 2: the question is still out
        _pump(app)
        assert spy.count(path) == 1, "a show asked again about a path whose question was still out"
        late.set()                                          # show 1's "missing" lands, for a superseded show
        assert _pump_until(app, lambda: spy.count(path) == 2), \
            "the late answer was not followed by the current show's own question"
        assert _checking(win, path), "a superseded show's late 'missing' knocked the row off the newer page"
        assert str(path) not in win._recent_alive
        fresh.set()
        assert _pump_until(app, lambda: _settled(win, path)), "the current show's own answer never landed"
    finally:
        late.set()
        fresh.set()
    assert win._recent_alive == {str(path): True}


def test_a_question_still_out_is_not_asked_again_by_the_next_show(win, app, tmp_path, monkeypatch):
    """Close from another tab is two Home shows back to back (the tab change, then Close's own refresh), and each
    show used to start a stat per path -- on a dead share, two more hung threads per visit. The second show asks
    nothing; the first show's "there" is taken by it when it lands."""
    paths = _recent_files(tmp_path, "one", "two")
    spy = _StatSpy(paths)
    gates = {p: threading.Event() for p in paths}
    spy.script = {p: [(gates[p], True)] for p in paths}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()
        win._refresh_home_status()
        assert _pump_until(app, lambda: all(spy.count(p) for p in paths))
        _pump(app)
        assert {p: spy.count(p) for p in paths} == {p: 1 for p in paths}, \
            "a back-to-back pair of shows asked twice about the same paths"
        for g in gates.values():
            g.set()
        assert _pump_until(app, lambda: all(_settled(win, p) for p in paths)), \
            "the newer show never took the answers its predecessor's questions brought back"
    finally:
        for g in gates.values():
            g.set()
    assert win._recent_alive == {p: True for p in paths}


def test_only_the_rows_home_can_show_are_asked_about(win, app, tmp_path, monkeypatch):
    """prefs keeps up to ten paths; Home lists six. Only the first six not known to be missing are asked about
    -- and when one comes back missing, the next one moves into view and is asked then."""
    paths = _recent_files(tmp_path, *[f"p{i}" for i in range(8)])
    spy = _StatSpy(paths)
    spy.script = {paths[0]: [(_open_gate(), False)]}     # the most recent turns out to be missing
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    assert _pump_until(app, lambda: all(_settled(win, p) for p in paths[1:7])
                       and str(paths[0]) not in _recent_labels(win)), "the row behind a missing one never settled"
    _pump(app, 8)
    assert [spy.count(p) for p in paths] == [1] * 7 + [0], \
        "Home asked about a path it cannot show (or never asked about the one that moved into view)"


def test_a_re_show_starts_from_checking(win, app, tmp_path, monkeypatch):
    """A show's answers are that show's: the next show asks again, and shows its rows as checking until its own
    answers land -- the previous show's answer is not passed off as this one's."""
    (path,) = _recent_files(tmp_path, "again")
    spy = _StatSpy([path])
    second = threading.Event()
    spy.script = {path: [(_open_gate(), True), (second, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()
        assert _pump_until(app, lambda: _settled(win, path))
        win._refresh_home_status()
        _pump(app)
        assert _checking(win, path), "a re-show displayed the previous show's answer as its own"
        assert spy.count(path) == 2
    finally:
        second.set()
    assert _pump_until(app, lambda: _settled(win, path))


def test_a_path_listed_twice_is_asked_about_once(win, app, tmp_path, monkeypatch):
    """A hand-edited prefs.json can list one path twice (``prefs.recent`` validates entries, it does not dedupe
    them): one question, not two."""
    p = tmp_path / "dup" / "campaign.toml"
    p.parent.mkdir(parents=True)
    p.write_text("", encoding="utf-8")
    prefs.put("recent", [{"kind": "campaign", "path": str(p)}, {"kind": "field", "path": str(p)}])
    assert [e["path"] for e in prefs.recent()] == [str(p), str(p)], "premise: the store keeps the duplicate"
    spy = _StatSpy([p])
    gate = threading.Event()
    spy.script = {str(p): [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    try:
        win.tabs.setCurrentWidget(win._welcome_tab)
        win._refresh_home_status()
        assert _pump_until(app, lambda: spy.count(p) >= 1)
        _pump(app)
        assert spy.count(p) == 1, "a path listed twice was asked about twice"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(str(p)) is True)
    finally:
        gate.set()


def test_a_recent_path_that_is_not_valid_utf16_still_gets_its_answer(win, app, tmp_path, monkeypatch):
    """A Windows file name need not be valid UTF-16, and Python keeps a lone surrogate as ``\\udcXX``. A typed
    ``str`` signal drops it on the way back to the GUI thread, so the answer landed under a different string
    than the row looks itself up by, and the row said "checking" forever, on every show."""
    odd = str(tmp_path / "a\udc80b" / "campaign.toml")
    prefs.put("recent", [{"kind": "campaign", "path": odd}])
    assert prefs.recent()[0]["path"] == odd, "premise: the store keeps the lone surrogate"
    spy = _StatSpy([odd])
    spy.script = {odd: [(_open_gate(), True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    assert _pump_until(app, lambda: spy.count(odd) == 1), "premise: the path was asked about"
    assert _pump_until(app, lambda: win._recent_alive.get(odd) is True), \
        f"the answer came back under another string: {list(win._recent_alive)!r}"
    assert win._recent_rows() == [({"kind": "campaign", "path": odd}, True)]


# ------------------------------------------------------------------------------- H2: Home under a live restyle
def _row_html(w, path):
    return _recent_labels(w)[str(path)].text().lower()


def test_home_rows_and_banner_take_a_live_theme_change_while_home_is_on_screen(win, app, tmp_path,
                                                                               monkeypatch):
    """Preferences previews a theme over Home. The Recent row's muted ink is inline HTML and its type icon a
    tinted pixmap, the banner's warning ink inline HTML: none of them hears the sheet, so they must be rebuilt.
    From the answers in hand: a restyle must not drop the row back to checking (that would flash on every pick)
    -- and that half can fail: a second stat of the path is HELD, so a restyle that re-stat'ed leaves the row
    checking."""
    (path,) = _recent_files(tmp_path, "themed")
    spy = _StatSpy([path])
    held = threading.Event()
    spy.script = {path: [(_open_gate(), True), (held, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    dark, light = pick_palette("dark"), pick_palette("light")
    assert dark["muted"].lower() != light["muted"].lower() and dark["accent"].lower() != light["accent"].lower()
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()
        assert _pump_until(app, lambda: _settled(win, path))
        assert dark["muted"].lower() in _row_html(win, path), "premise: the row carries the dark muted ink"
        win.retheme(light)
        _pump(app)
        assert light["muted"].lower() in _row_html(win, path) and dark["muted"].lower() not in _row_html(win, path), \
            "the Recent row kept the old palette's ink after a live theme change"
        accent = icons.pixmap("campaign", derive(dict(light))["accent_text"], 14).toImage()
        assert [ic.pixmap().toImage() == accent for ic in _recent_icons(win)] == [True], \
            "the Recent row's type icon kept the old accent"
        # the banner's ink is warn_text, the TEXT rung of warn (batch 9, R3: raw warn read 3.89:1 in light)
        assert derive(dict(light))["warn_text"].lower() in win._home_setup.text().lower(), \
            "the setup banner kept the old palette's warning ink"
        assert not _checking(win, path) and spy.count(path) == 1, \
            "a restyle re-stat'ed: every row flashes back to checking on a theme pick"
    finally:
        held.set()


def test_home_step_numbers_take_a_live_text_size_change(win, app):
    """The get-started step number's size is an inline font-size (its role is spent on the colour), so the dial's
    re-render of the sheet cannot reach it. The real number: the label's pixel size against the type table."""
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    _pump(app)

    def numbers():
        return [lab for lab in win._start_box.findChildren(QLabel) if lab.text().isdigit()]
    assert numbers(), "premise: a newcomer's guide shows numbered steps (no install, no history)"
    for lab in numbers():
        lab.ensurePolished()
        assert lab.font().pixelSize() == type_px("type_body", 100)
    win._apply_text_scale(150)
    _pump(app)
    sizes = []
    for lab in numbers():
        lab.ensurePolished()
        sizes.append(lab.font().pixelSize())
    assert sizes and set(sizes) == {type_px("type_body", 150)}, \
        f"the step numbers stayed {sizes}px after the dial moved to 150% ({type_px('type_body', 150)}px)"


@pytest.mark.parametrize("change", ["theme", "scale", "density"])
def test_each_live_restyle_rebuilds_home_only_while_it_is_on_screen(win, app, monkeypatch, change):
    """The call sites: each of the three live restyles re-renders Home when Home is current -- without a re-stat
    -- and leaves a hidden Home to its next show (which rebuilds it anyway)."""
    calls = []
    monkeypatch.setattr(win, "_refresh_home_status", lambda restat=True: calls.append(restat))
    act = {"theme": lambda: win.retheme(pick_palette("light")),
           "scale": lambda: win._apply_text_scale(125),
           "density": lambda: win._apply_density("compact")}[change]
    win.tabs.setCurrentWidget(win.build_deploy)
    _pump(app)
    calls.clear()
    act()
    assert calls == [], f"a {change} change rebuilt a Home nobody can see"
    win.tabs.setCurrentWidget(win._welcome_tab)              # the show itself refreshes (with a re-stat)
    _pump(app)
    calls.clear()
    act()
    assert calls == [False], f"a {change} change on Home must rebuild it once, from the answers in hand"


# --------------------------------------------------------------------------------------- H3: the drift chip
class _Bar:
    """The status bar's one call the drift chip makes: what it said, in order."""

    def __init__(self):
        self.said = []

    def showMessage(self, msg, *_a):                     # noqa: N802 (the Qt name)
        self.said.append(msg)


def _drift_stub(tmp_path, members, docs=None):
    """The slice of a Workspace that _drift_files reads: a campaign target, its member map, the open docs, the
    Battle tab (nothing open in it, and no battle in the campaign), and the status bar a failure is said on."""
    camp = tmp_path / "campaign.toml"
    camp.write_text('[campaign]\nname = "C"\n', encoding="utf-8")
    bar = _Bar()
    stub = SimpleNamespace(plan=SimpleNamespace(battles=[]), campaign_path=camp, member_paths=members, _docs=docs or {},
                           battle=SimpleNamespace(path=None, data={}),
                           _deploy_target=lambda: str(camp), statusBar=lambda: bar, bar=bar)
    stub._drift_log_once = MethodType(shell.Workspace._drift_log_once, stub)
    return stub


def test_the_live_drift_count_reads_unopened_members_through_the_parse_cache(tmp_path, monkeypatch):
    """On every typing pause the chip re-read every UNOPENED member raw. They go through ``tomlcache.load_toml``
    now (mtime+size keyed, a private copy each call); the open member is the live doc, and the deploy snapshot
    still reads the disk fresh."""
    a, b, c = (tmp_path / f"{n}.field.toml" for n in "abc")
    for n, p in zip("abc", (a, b, c)):
        p.write_text(f'[field]\nname = "{n}"\n', encoding="utf-8")
    seen = []

    def load_toml(path):
        seen.append(Path(path))
        with open(path, "rb") as fh:
            return tomllib.load(fh)
    monkeypatch.setattr(shell, "tomlcache", SimpleNamespace(load_toml=load_toml), raising=False)
    live = SimpleNamespace(path=str(c), data={"field": {"name": "edited, unsaved"}})
    stub = _drift_stub(tmp_path, {"A": str(a), "B": str(b), "C": str(c)}, {"C": live})
    out = shell.Workspace._drift_files(stub)
    assert out["C"] == {"field": {"name": "edited, unsaved"}}, "the open member is what the user is looking at"
    assert out["A"] == {"field": {"name": "a"}} and out["B"] == {"field": {"name": "b"}}
    assert sorted(seen) == sorted([tmp_path / "campaign.toml", a, b]), \
        f"the live count parsed unopened members around the cache (through it: {seen})"
    seen.clear()
    disk = shell.Workspace._drift_files(stub, from_disk=True)
    assert seen == [] and disk["C"] == {"field": {"name": "c"}}, "the snapshot reads the deployed bytes fresh"


def test_a_member_the_chip_cannot_read_is_said_once_where_the_user_can_read_it(app, tmp_path, caplog):
    """An unreadable member is left out of the count -- and SAID, once, not on every typing pause. The log alone
    reached nobody (the app runs under pythonw: no stderr, no handler), so the sinks fenced here are the ones a
    user reads: one status-bar line naming the file, and the chip's tooltip and accessible description, which
    name it for as long as it is left out."""
    bad = tmp_path / "bad.field.toml"
    bad.write_text("[field\nname = ", encoding="utf-8")
    stub = _drift_stub(tmp_path, {"BAD": str(bad)})
    caplog.set_level(logging.WARNING, logger=shell.__name__)
    for _ in range(3):
        assert "BAD" not in shell.Workspace._drift_files(stub)
    hits = [r for r in caplog.records if str(bad) in r.getMessage()]
    assert len(hits) == 1 and hits[0].levelno == logging.WARNING, f"logged {len(hits)} times, not once"
    assert len(stub.bar.said) == 1 and "bad.field.toml" in stub.bar.said[0], \
        f"the failure must be said once on the status bar, naming the file (said: {stub.bar.said})"
    holder = QWidget()                                   # a parent, so showing the chip opens no window
    chip = QToolButton(holder)
    stub.drift_chip = chip
    stub._drift_changes = lambda: (shell.Workspace._drift_files(stub), ({"when": time.time()}, []))[1]
    shell.Workspace._refresh_drift_chip(stub)
    assert not chip.isHidden(), "premise: a deployed project shows the chip"
    assert "bad.field.toml" in chip.toolTip(), f"the chip's tooltip hides a member left out: {chip.toolTip()!r}"
    assert "bad.field.toml" in chip.accessibleDescription(), "a screen reader is not told the count is short"
    assert len(stub.bar.said) == 1, "a refresh repeated the status-bar line"
    bad.write_text('[field]\nname = "fixed"\n', encoding="utf-8")
    shell.Workspace._refresh_drift_chip(stub)
    assert "bad.field.toml" not in chip.toolTip() and chip.accessibleDescription() == "", \
        "the chip still names a member that reads again"


def test_a_drift_comparison_that_fails_is_said_not_hidden(caplog):
    """The chip swallowed EVERY exception and hid itself: a bug in the comparison looked exactly like "never
    deployed". It still hides (a diagnostic never breaks the UI), but the failure is logged with its traceback
    and said on the status bar, once."""
    class _Chip:
        visible = True

        def setVisible(self, on):                          # noqa: N802 (the Qt name)
            self.visible = on

    def boom():
        raise RuntimeError("snapshot unreadable")
    bar = _Bar()
    stub = SimpleNamespace(drift_chip=_Chip(), _drift_changes=boom, statusBar=lambda: bar)
    stub._drift_log_once = MethodType(shell.Workspace._drift_log_once, stub)
    caplog.set_level(logging.WARNING, logger=shell.__name__)
    shell.Workspace._refresh_drift_chip(stub)
    shell.Workspace._refresh_drift_chip(stub)
    assert stub.drift_chip.visible is False, "a failed comparison still hides the chip rather than lying"
    hits = [r for r in caplog.records if r.exc_info and "snapshot unreadable" in str(r.exc_info[1])]
    assert len(hits) == 1, f"the swallowed failure must be logged once, with its traceback (got {len(hits)})"
    assert len(bar.said) == 1 and "snapshot unreadable" in bar.said[0] and "hidden" in bar.said[0], \
        f"the failure must be said once on the status bar, with what it costs (said: {bar.said})"


def test_a_new_project_re_arms_the_drift_reports(tmp_path):
    """Once per distinct failure PER PROJECT: opening a project (_drift_reset) makes its failures news again,
    even when they are worded the same."""
    bad = tmp_path / "bad.field.toml"
    bad.write_text("[field\n", encoding="utf-8")
    stub = _drift_stub(tmp_path, {"BAD": str(bad)})
    stub._refresh_drift_chip = lambda: None
    shell.Workspace._drift_files(stub)
    shell.Workspace._drift_files(stub)
    assert len(stub.bar.said) == 1, "premise: said once per failure"
    shell.Workspace._drift_reset(stub)
    shell.Workspace._drift_files(stub)
    assert len(stub.bar.said) == 2, "a newly opened project's failure was swallowed as already said"


# ---------------------------------------------------------------------------------------- H4: the toolbar
def _door(w):
    return w._toolbar.findChild(QToolButton, "qt_toolbar_ext_button")


def _search(w):
    return w.findChild(QPushButton, "search")


def _squeeze_to_the_floor(w):
    """The window at its FLOOR (Qt clamps a resize to the layout's minimum). Offscreen, the stubbed fonts make
    the main bar wider than that, so its tail folds into the door -- a real squeeze, whatever its px (the one the
    audit named, 1280px at 125/150%, is checked natively with gui_snap)."""
    w.resize(1, 600)


@pytest.mark.parametrize("squeeze", ["floor", "dial150"])
def test_search_and_the_gear_never_fold_into_the_overflow(win, app, squeeze):
    """Squeezed (the window at its floor, or 150% text), the bar folds its tail into the door. Search and the gear
    are no longer its tail: they ride the pinned bar, as its one item, so they stay on screen."""
    if squeeze == "floor":
        _squeeze_to_the_floor(win)
    else:
        win._apply_text_scale(150)
    _pump(app, 8)
    assert _door(win) is not None and _door(win).isVisible(), "premise: the squeeze is real (the door shows)"
    search, gear = _search(win), win._settings_btn
    assert search.isVisible(), "the Ctrl-K search folded into the overflow door"
    assert gear.isVisible(), "the Settings gear folded into the overflow door"
    for w_ in (search, gear):
        assert not win._toolbar.isAncestorOf(w_), "a pinned control sits in the bar that folds"
        assert win._toolbar_pinned.isAncestorOf(w_)
    pinned_door = win._toolbar_pinned.findChild(QToolButton, "qt_toolbar_ext_button")
    assert pinned_door is None or not pinned_door.isVisible(), "the pinned bar must never need a door of its own"
    assert len(win._toolbar_pinned.actions()) == 1, "ONE item: a bar always shows its first item, folds the rest"


def _icon_slot(btn):
    """The icon size a QToolButton PAINTS with -- its style option's, which is where a toolbar parent's size
    is applied (QToolButton::initStyleOption), not ``iconSize()``."""
    opt = QStyleOptionToolButton()
    btn.initStyleOption(opt)
    return opt.iconSize.toTuple()                        # a copy: the option's QSize dies with the option


def test_the_pinned_gear_keeps_its_toolbar_look(win, app):
    """Moved into a row widget, the gear lost what Qt grants only a QToolBar's DIRECT child: the bar's icon slot
    (it fell back to the 16px button default, so its 18px glyph was SCALED DOWN), auto-raise, and its height
    beside the pill. The real numbers: the slot against the glyph's own pixmap, the PAINTED ink against that
    glyph drawn alone over the gear's own fill, auto-raise against a button whose parent IS the main bar, and
    the height against the pill -- also with the pill made taller than the gear (as a big text rung makes it,
    natively), where the gear must stand as tall."""
    gear, search, ref = win._settings_btn, _search(win), win._field_btn
    assert ref.parentWidget() is win._toolbar and gear.parentWidget() is not win._toolbar_pinned, \
        "premise: the reference is a bar's direct child, and the gear is not"
    glyph = max(s.width() for s in gear.icon().availableSizes())
    assert glyph == shell.Workspace._GEAR_ICON, "premise: the gear's icon is the pixmap rendered at its size"
    assert min(_icon_slot(gear)) >= glyph, \
        f"the gear paints its {glyph}px glyph in a {_icon_slot(gear)} slot -- scaled down"
    ink = QColor(win._icon_color("text"))
    shot = gear.grab().toImage()
    alone = icons.pixmap("settings", win._icon_color("text"), glyph).toImage()
    ref_img = QImage(alone.size(), QImage.Format.Format_ARGB32)
    ref_img.fill(shot.pixelColor(3, shot.height() // 2))      # the gear's own fill, clear of the glyph
    p = QPainter(ref_img)
    p.drawImage(0, 0, alone)
    p.end()
    want, got = _ink_box(ref_img, ink), _ink_box(shot, ink)
    assert want[0] >= 8 and want[1] >= 8, f"premise: the glyph has a body ({want})"
    assert got == want, f"the gear paints its glyph at {got}px against the glyph's own {want}px"
    assert gear.autoRaise() is True and gear.autoRaise() == ref.autoRaise(), "the gear lost the toolbar's auto-raise"
    assert gear.height() == search.height(), f"the gear ({gear.height()}px) and the pill ({search.height()}px)"
    search.setMinimumHeight(gear.sizeHint().height() + 14)
    _pump(app, 8)
    assert search.height() >= gear.sizeHint().height() + 14, "premise: the pill is now taller than the gear's hint"
    assert gear.height() == search.height(), \
        f"beside a taller pill the gear stayed {gear.height()}px against the pill's {search.height()}px"


def test_the_pinned_pair_costs_the_toolbar_line_no_more_than_one_bar_did(win, app):
    """THE 1280px BUDGET (style.py: at 100% every item fits, 15/15). In one bar the pair's tail cost two spacings
    around the old spacer, the pill's 150px floor, one more spacing, the gear (in the bar's icon slot) and the
    bar's right margin. A second bar costs its own margins instead -- 8px more -- and natively that folded Info
    Hub into the door at 100% (with the gear in the bar's slot and the pill's floor at 150). Font-independent
    accounting, so it holds offscreen: an explicit floor, the gear's icon slot plus its padding, the bars' QSS
    margins and spacing."""
    tb, pin, gear = win._toolbar, win._toolbar_pinned, win._settings_btn
    lay = tb.layout()
    margin, space = lay.contentsMargins().right(), lay.spacing()
    assert margin > 0 and space > 0, "premise: the bar is padded and spaced by the sheet"
    gear_in_one_bar = gear.width() - _icon_slot(gear)[0] + tb.iconSize().width()   # the same box, the bar's slot
    one_bar = 2 * space + 150 + space + gear_in_one_bar + margin
    two_bars = margin + pin.minimumSizeHint().width()       # the main bar's right margin, then the pinned bar
    assert two_bars <= one_bar, \
        f"the pinned pair's floor costs the line {two_bars}px where the one-bar tail cost {one_bar}px"


def test_the_toolbar_strip_offers_no_blank_row_that_hides_a_bar(win, app):
    """A right-click on the strip opened QMainWindow's popup: one BLANK checkable row per bar (they have no title),
    and unchecking the pinned bar's hid Search and the gear -- kept hidden by saveState, with nothing left to
    right-click. With no visible row, QMainWindow does not open the popup at all."""
    menu = win.createPopupMenu()
    rows = [] if menu is None else [a for a in menu.actions() if a.isVisible()]
    assert rows == [], f"the strip's right-click offers {len(rows)} row(s) that hide a toolbar"
    assert menu is None or menu.isEmpty(), "an empty popup would still open"


def test_both_toolbars_are_named_so_saving_the_layout_warns_about_neither(win, app):
    """saveState() keys a bar by its objectName: an unnamed bar prints "'objectName' not set" on every save, and
    is matched back on restore only by its position among the unnamed."""
    names = [win._toolbar.objectName(), win._toolbar_pinned.objectName()]
    assert all(names) and len(set(names)) == 2, f"the toolbars' names: {names}"
    msgs = []
    prev = qInstallMessageHandler(lambda _mode, _ctx, msg: msgs.append(msg))
    try:
        win.saveState(shell._LAYOUT_VERSION)
    finally:
        qInstallMessageHandler(prev)
    assert [m for m in msgs if "objectName" in m] == [], f"saving the layout warned: {msgs}"


def _ink_box(img: QImage, color: QColor, tol=48):
    """The bounding box (w, h) of the pixels within ``tol`` of ``color`` (per channel, alpha > 96)."""
    xs, ys = [], []
    r0, g0, b0 = color.red(), color.green(), color.blue()
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() > 96 and abs(c.red() - r0) <= tol and abs(c.green() - g0) <= tol \
                    and abs(c.blue() - b0) <= tol:
                xs.append(x)
                ys.append(y)
    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1) if xs else (0, 0)


def test_the_overflow_door_paints_its_chevron_at_the_icons_own_size(win, app):
    """The door's width is a style metric, so its padding decided what was left for the chevron -- the toolbar
    pad plus the dropdown rule's 20px right pad left less than nothing, and it painted about 2x3px. The real
    number: the chevron the door paints against the same icon rendered on its own."""
    _squeeze_to_the_floor(win)
    _pump(app, 8)
    door = _door(win)
    assert door is not None and door.isVisible(), "premise: the squeeze is real (the door shows)"
    ink = QColor(win._icon_color("text"))
    grab = door.grab().toImage()
    # Like for like: the reference chevron composited over the door's OWN fill (sampled inside its border,
    # clear of the glyph), so its anti-aliased edge blends exactly as the painted one does.
    ref = QImage(icons.pixmap("chevron-right", win._icon_color("text"), 16).toImage().size(),
                 QImage.Format.Format_ARGB32)
    ref.fill(grab.pixelColor(3, grab.height() // 2))
    p = QPainter(ref)
    p.drawImage(0, 0, icons.pixmap("chevron-right", win._icon_color("text"), 16).toImage())
    p.end()
    rw, rh = _ink_box(ref, ink)
    assert rw >= 3 and rh >= 6, f"premise: the chevron icon itself has a body ({rw}x{rh})"
    gw, gh = _ink_box(grab, ink)
    assert gw >= rw - 1 and gh >= rh - 1, \
        f"the overflow door paints its chevron at {gw}x{gh}px against the icon's own {rw}x{rh}px"


def test_an_old_one_bar_layout_restores_with_the_pinned_bar_on_the_same_line(win, app):
    """THE LIFECYCLE: every existing prefs.json holds a window state saved with ONE (unnamed) toolbar. Restoring
    it must leave the pinned bar on the main bar's line, to its right -- not on a line of its own, not first.
    And a state saved by THIS layout round-trips the same way."""
    old = QMainWindow()
    bar = QToolBar()
    bar.setMovable(False)
    old.addToolBar(bar)
    blob = old.saveState(shell._LAYOUT_VERSION)

    def check(what):
        _pump(app, 8)
        tb, pin = win._toolbar, win._toolbar_pinned
        assert win.toolBarArea(tb) == win.toolBarArea(pin) == Qt.ToolBarArea.TopToolBarArea, what
        assert not win.toolBarBreak(pin), f"{what}: the pinned bar starts a line of its own"
        assert pin.y() == tb.y(), f"{what}: the two bars are on different lines"
        assert pin.x() >= tb.x() + tb.width() - 1, f"{what}: the pinned bar is not right of the main bar"
        assert pin.isVisible() and tb.isVisible(), what
    try:
        check("a fresh window")
        assert win.restoreState(blob, shell._LAYOUT_VERSION), "premise: Qt accepted the old one-bar state"
        check("an old one-bar state")
        assert win.restoreState(win.saveState(shell._LAYOUT_VERSION), shell._LAYOUT_VERSION)
        check("this layout's own state")
    finally:
        old.close()
        old.deleteLater()


def test_no_workspace_here_scans_the_real_revert_cache(app, _no_real_install, monkeypatch):
    """The pin above, proven at the call site that spends it: the Build tab's ledger scans the revert cache while
    the window builds, and from any checkout that was the MAIN repo's tools/scroll_out (the developer's own
    deploy history) until this file pinned it."""
    from ff9mapkit.editor import jobs
    seen, real = [], jobs.scan_deployed_reverts

    def spy(dict_patch, scroll_dir, **kw):
        seen.append(scroll_dir)
        return real(dict_patch, scroll_dir, **kw)

    monkeypatch.setattr(jobs, "scan_deployed_reverts", spy)
    w = shell.Workspace(pick_palette("dark"))
    try:
        assert seen, "the premise: building a Workspace scans the revert cache"
        assert all(s in (_no_real_install, None) for s in seen), f"a scan read outside the pinned cache: {seen}"
    finally:
        w.hide()

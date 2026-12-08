"""Shell Recent fences, batch 9 (GUI audit, the shell_recent lane): the launch restore and every Reopen ask a
worker thread, never the window's; the warning lines read as text in every palette.

* R1 -- ``restore_last_session`` (Reopen the last project on launch, on by default) stat'ed each Recent path on
  the GUI thread until one lived, so a Recent project on a dead network share froze the launch for the OS
  timeout, per dead entry. It spends Home's own stat worker now: an answer Home already brought back is taken,
  a question Home already has out is not asked twice, the status bar says which project is being checked, and
  the first one that is there opens on the GUI thread when its answer lands. A late answer is DROPPED when the
  author has opened something else meanwhile, and HELD while a dialog is up; when nothing on the list can be
  found the status bar says so, and nothing is pruned. The open runs under the wait cursor main() used to hold
  around the whole restore (a Reopen the author picked gets none), and a project that fails to load is said on
  the status bar, not raised out of a queued slot.
* R2 -- ``_open_recent`` stat'ed its path on the GUI thread before opening or pruning, so the Ctrl-K palette's
  'Reopen X' rows froze on a dead share. Every caller -- the palette rows, Home's Recent rows, Home's lede Open,
  the launch restore -- now opens with no stat on the GUI thread: Home's two pass the answer their worker
  brought back, the palette asks a worker and opens (or prunes, and says so) when the answer lands.
* R3 -- the warning lines (Home's setup banner; the Inspector's malformed-entry line, its "N rows with a
  problem" line, its "destination not in this campaign" line, and each per-row problem) wrote raw ``warn`` as
  TEXT ink: 3.89:1 on the page in light, 3.14:1 in solarized-light. They take ``warn_text`` now, which clears
  4.5 on the ground each is drawn on in all 8 palettes (the ink read from the rich text, the ground from the
  rendered pixels AND the token), and a live theme switch re-renders the Inspector's card.

Offscreen. Nothing here claims a width: the colour fences read hex and pixels (font-independent). Nothing reads
the developer's machine: every install lookup answers "no game" (``_no_real_install``, proven by
``test_no_test_here_finds_the_real_install``), the prefs store is the root conftest's per-test pin, the Recent
paths are tmp files, the stat seam is the shell module's own ``Path`` name swapped for a recording subclass
(the worker reaches it through the module name ``_recent_path_alive``), every project open a reopen makes is
an instance stub (the author's own opens are real loose fields under ``tmp_path``), the one dialog is a plain
QDialog shown and rejected in-test, and no prompt is opened. Widgets are drained deterministically (THE GC-CHILD
LAW).
"""
from __future__ import annotations

import collections
import os
import re
import threading
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect, Qt           # noqa: E402
from PySide6.QtGui import QImage                                                 # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QLabel                      # noqa: E402

from ff9mapkit import config, prefs                                              # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, derive, pick_palette       # noqa: E402
from ff9mapkit.workspace import anim, shell                                      # noqa: E402

_MAIN = threading.get_ident()
_CHECKING = "checking that it is still there"
_PALETTES = sorted(THEMES)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: every install lookup answers "no game", as on a machine without FF9 (the shape of
    tests/test_worldforest.py's pin), and the deploy state a Workspace reads while it builds answers from tmp."""
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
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
    """THE GC-CHILD LAW's teardown half: every window and dialog built here is parked by qt_drain."""
    yield
    qt_drain()


@pytest.fixture
def win(app):
    anim.set_enabled(False)
    pal = pick_palette("dark")
    shell._apply_app_theme(app, pal)
    w = shell.Workspace(pal)
    w.resize(1280, 850)
    w.show()
    _pump(app)
    yield w
    w.close()


def _pump(app, n=4):
    """processEvents does NOT deliver DeferredDelete (only a running loop does): flush them as the loop would."""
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


# ------------------------------------------------------------------------------------------ the stat seam
class _StatSpy:
    """Records every ``exists()`` on a watched path: which path, on which thread. A call OFF the GUI thread can be
    scripted to wait for a gate and answer a fixed value; a GUI-thread call never waits (if the code under test
    stats there, the fence must FAIL on the record, not hang on the gate). The shape of batch 8's spy
    (test_workspace_shell_chrome_b8)."""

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


def _recent_files(tmp_path, *names, kind="campaign"):
    """Real files on a tmp disk, recorded in the (pinned, per-test) prefs store, the first name most recent."""
    for n in reversed(names):
        p = tmp_path / n / "campaign.toml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("", encoding="utf-8")
        prefs.add_recent(kind, p)
    return [e["path"] for e in prefs.recent()]


def _stub_opens(win, monkeypatch):
    """Every project open the code under test makes: (path, thread). No project is really loaded."""
    opened = []
    for name in ("open_journey", "open_campaign", "open_field", "open_save"):
        monkeypatch.setattr(win, name, lambda p, **_k: opened.append((str(p), threading.get_ident())) or True)
    return opened


def _said(win):
    return win.statusBar().currentMessage()


_FIELD = """[field]
id = 30998
name = "GLEN"
area = 11

[camera]
borrow = "c.bgx"

[player]
spawn = [0, 0]

[[npc]]
name = "Typo"
preset = "vivvi"
pos = [0, 400]

[[gateway]]
to = 31999
zone = [[-50, -50], [50, -50], [50, 50], [-50, 50]]
"""


def _loose(tmp_path):
    """A loose field GLEN: an NPC with an unknown preset (a row problem) and a gateway to a field that is in no
    campaign and is no real field (a broken destination)."""
    d = tmp_path / "GLEN"
    d.mkdir()
    p = d / "GLEN.field.toml"
    p.write_text(_FIELD, encoding="utf-8")
    return p


# ===================================================================== R1: the launch restore asks a worker
def test_the_launch_restore_never_stats_on_the_window_thread_and_opens_the_first_living_path(win, app, tmp_path,
                                                                                            monkeypatch):
    """THE FREEZE: restore_last_session stat'ed each Recent path on the GUI thread until one lived -- a dead share
    held the launch for the OS timeout. The most recent path here is a dead share (its stat is HELD, then answers
    "missing"); the next is there. While the first answer is out the window's thread has stat'ed nothing,
    nothing is open, and the status bar names the project being checked; when it lands "missing", the next path
    is asked and opened, on the GUI thread."""
    dead, live = _recent_files(tmp_path, "nas", "local")
    spy = _StatSpy([dead, live])
    gate = threading.Event()
    spy.script = {dead: [(gate, False)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    try:
        assert win.restore_last_session() is True, "there is a project to reopen"
        assert _pump_until(app, lambda: spy.count(dead) == 1), "the most recent path was never asked about"
        _pump(app)
        assert spy.on_gui() == [], f"the restore stat'ed {spy.on_gui()} on the GUI thread -- a dead share freezes"
        assert opened == [], "the restore opened something before the most recent path's answer landed"
        assert "Reopening nas" in _said(win) and _CHECKING in _said(win), \
            f"the status bar does not say which project is being checked: {_said(win)!r}"
        gate.set()
        assert _pump_until(app, lambda: opened), "the next living path was never opened"
    finally:
        gate.set()
    assert opened == [(live, _MAIN)], "the restore opened the wrong path, or opened it off the GUI thread"
    assert spy.on_gui() == [] and spy.count(live) == 1, "a path was stat'ed on the GUI thread, or asked twice"
    assert _CHECKING not in _said(win), "the 'checking' line outlived the answer"
    assert getattr(win, "_reopen", None) is None


def test_the_restore_spends_homes_answers_and_never_asks_a_path_twice(win, app, tmp_path, monkeypatch):
    """Home asks about its Recent rows while it is built, so at launch the restore's question is usually already
    out -- or answered. A question already out is not asked again (one hung thread per dead share, not two),
    and an answer already in hand is taken: the restore opens at once, without a stat."""
    (path,) = _recent_files(tmp_path, "home")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()                        # Home's show asks about the path (held)
        assert _pump_until(app, lambda: spy.count(path) == 1)
        assert win.restore_last_session() is True
        _pump(app)
        assert spy.count(path) == 1, "the restore asked again about a path Home's question is still out on"
        gate.set()
        assert _pump_until(app, lambda: opened), "Home's answer never reached the restore"
    finally:
        gate.set()
    assert opened == [(path, _MAIN)] and spy.on_gui() == []
    # ...and an answer already IN HAND opens at once, with no question at all
    opened.clear()
    assert win._recent_alive == {path: True}, "premise: Home holds a 'there' for the path"
    assert win.restore_last_session() is True
    assert opened == [(path, _MAIN)], "the restore did not take the answer Home already had"
    assert spy.count(path) == 1 and spy.on_gui() == [], "the restore stat'ed a path whose answer was in hand"


@pytest.mark.parametrize("asker", ["restore", "palette"])
def test_a_late_answer_never_yanks_a_project_the_author_opened_meanwhile(win, app, tmp_path, monkeypatch, asker):
    """The dead share's answer can take tens of seconds. If the author has opened something themselves in that
    time, the reopen is DROPPED when its answer lands: the project they are in is not swapped out from under
    them, and the "checking" line goes with it. The author's open is a REAL open (a loose field), so the stamp
    the reopen judges is the one production code changes."""
    (path,) = _recent_files(tmp_path, "slow")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    reopened = []
    monkeypatch.setattr(win, "open_campaign", lambda p, **_k: reopened.append(str(p)) or True)
    try:
        if asker == "restore":
            assert win.restore_last_session() is True
        else:
            row = next(cb for lbl, kind, cb in win._command_index() if kind == "recent")
            row()
        assert _pump_until(app, lambda: spy.count(path) == 1)
        assert win.open_field(_loose(tmp_path)), "premise: the author opens a field of their own"
        gate.set()
        assert _pump_until(app, lambda: getattr(win, "_reopen", None) is None), "the late answer was never judged"
        _pump(app)
    finally:
        gate.set()
    assert reopened == [], "a late answer opened the old project over the one the author had just opened"
    assert win._loose == "GLEN", "the author's field is no longer the one open"
    assert _CHECKING not in _said(win), "the dropped reopen left its 'checking' line up"


def test_a_reopen_waits_out_a_dialog_the_author_has_open(win, app, tmp_path, monkeypatch):
    """Opened underneath a dialog the author is using (Open, New Field, Preferences), a project would change
    what that dialog then acts on. The answer lands while a modal dialog is up: nothing opens until it closes,
    and then the reopen goes ahead (the dialog opened nothing, so the stamp still holds)."""
    (path,) = _recent_files(tmp_path, "held")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    dlg = QDialog(win)
    dlg.setModal(True)
    try:
        assert win.restore_last_session() is True
        assert _pump_until(app, lambda: spy.count(path) == 1)
        dlg.show()
        assert QApplication.activeModalWidget() is dlg, "premise: a modal dialog is up"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(path) is True), "the answer never landed"
        end = time.monotonic() + 3 * win._REOPEN_HOLD_MS / 1000
        while time.monotonic() < end:
            _pump(app, 1)
            time.sleep(0.01)
        assert opened == [], "the reopen opened a project underneath a dialog the author had open"
        assert getattr(win, "_reopen", None) is not None, "the reopen was dropped instead of held"
        assert _said(win) == "Reopening held when the open dialog closes…", _said(win)
        dlg.reject()
        assert _pump_until(app, lambda: opened), "the held reopen never went ahead once the dialog closed"
    finally:
        gate.set()
        dlg.reject()
    assert opened == [(path, _MAIN)]


def test_a_restore_that_finds_nothing_says_so_and_prunes_nothing(win, app, tmp_path, monkeypatch):
    """Every Recent path comes back "missing" (a share that is down at launch): nothing opens, the status bar
    says so in plain words, and the list is left as it was -- the share may be back tomorrow."""
    paths = _recent_files(tmp_path, "a", "b")
    spy = _StatSpy(paths)
    spy.script = {p: [(threading.Event(), False)] for p in paths}
    for p in paths:
        spy.script[p][0][0].set()
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    assert win.restore_last_session() is True
    assert _pump_until(app, lambda: getattr(win, "_reopen", None) is None), "the restore never finished"
    assert opened == [] and spy.on_gui() == []
    assert _said(win) == "Nothing reopened: none of your recent projects can be found right now.", _said(win)
    assert [e["path"] for e in prefs.recent()] == paths, "the launch restore pruned a path it could not reach"


@pytest.mark.parametrize("asker", ["restore", "palette"])
def test_only_the_launch_restore_opens_under_a_wait_cursor(win, app, tmp_path, monkeypatch, asker):
    """main() held a wait cursor over the whole old restore; the open now happens when the answer lands, so the
    cursor rides on that open -- and comes off after it. A Reopen the author picked gets none: its open can ask
    about unsaved edits, and a wait cursor over that question says the window is not listening."""
    (path,) = _recent_files(tmp_path, "cursor")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    shapes = []

    def _open(p, **_k):
        c = QApplication.overrideCursor()
        shapes.append(None if c is None else c.shape())
        return True
    monkeypatch.setattr(win, "open_campaign", _open)
    try:
        win.restore_last_session() if asker == "restore" else _palette_click(win)
        assert _pump_until(app, lambda: spy.count(path) == 1)
        gate.set()
        assert _pump_until(app, lambda: shapes), "the path never opened"
    finally:
        gate.set()
    assert shapes == [Qt.CursorShape.WaitCursor if asker == "restore" else None], shapes
    assert QApplication.overrideCursor() is None, "the wait cursor outlived the open"


def test_a_project_that_fails_to_reopen_is_said_and_takes_nothing_down(win, app, tmp_path, monkeypatch):
    """The open now runs in a queued slot, where an exception reaches nobody: a project that fails to load is
    logged and SAID on the status bar, and the wait cursor comes off."""
    (path,) = _recent_files(tmp_path, "broken")
    spy = _StatSpy([path])
    spy.script = {path: [(threading.Event(), True)]}
    spy.script[path][0][0].set()
    monkeypatch.setattr(shell, "Path", spy.path_class())

    def _boom(p, **_k):
        raise ValueError("not a campaign file")
    monkeypatch.setattr(win, "open_campaign", _boom)
    assert win.restore_last_session() is True
    assert _pump_until(app, lambda: getattr(win, "_reopen", None) is None and "broken" in _said(win))
    assert _said(win) == "Could not reopen broken: not a campaign file", _said(win)
    assert QApplication.overrideCursor() is None


def test_an_empty_recent_list_restores_nothing_and_asks_nothing(win, app, monkeypatch):
    """The newcomer: nothing to reopen, nothing asked, nothing said."""
    spy = _StatSpy([])
    monkeypatch.setattr(shell, "Path", spy.path_class())
    assert prefs.recent() == []
    assert win.restore_last_session() is False
    assert getattr(win, "_reopen", None) is None and _CHECKING not in _said(win)


# ============================================================== R2: every caller of _open_recent, off-thread
def _lede_click(win):
    win._lede_btn.click()


def _row_click(win):
    labs = [lab for lab in win._recent_box.findChildren(QLabel) if "<a " in lab.text().lower()]
    if labs:
        labs[0].linkActivated.emit("open")


def _palette_click(win):
    next(cb for lbl, kind, cb in win._command_index() if kind == "recent")()


@pytest.mark.parametrize("caller", ["palette", "home_row", "home_lede", "restore"])
def test_every_reopen_caller_checks_off_the_window_thread(win, app, tmp_path, monkeypatch, caller):
    """THE CALL-SITE LAW, per caller of _open_recent. Each is driven the way the author drives it, with the
    path's stat HELD: nothing is stat'ed on the GUI thread and nothing opens until the answer lands; then the
    path opens, on the GUI thread, once."""
    (path,) = _recent_files(tmp_path, "share")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    home = caller.startswith("home")
    try:
        if home:
            win.tabs.setCurrentWidget(win._welcome_tab)
            win._refresh_home_status()
            assert _pump_until(app, lambda: spy.count(path) == 1)
        click = {"palette": _palette_click, "home_row": _row_click, "home_lede": _lede_click,
                 "restore": lambda w: w.restore_last_session()}[caller]
        click(win)
        _pump(app)
        assert spy.on_gui() == [], f"{caller}: stat'ed {spy.on_gui()} on the GUI thread -- a dead share freezes"
        assert opened == [], f"{caller}: opened a path before its answer landed"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(path) is True), "the answer never landed"
        _pump(app)
        if home:
            click(win)                     # Home's two open on the answer their worker brought back
        assert _pump_until(app, lambda: opened), f"{caller}: the path never opened once its answer was in"
    finally:
        gate.set()
    assert opened == [(path, _MAIN)], f"{caller}: opened {opened}"
    assert spy.on_gui() == [] and spy.count(path) == 1, f"{caller}: asked again, or on the GUI thread"


def test_a_palette_reopen_of_a_vanished_path_prunes_it_and_says_so_when_the_answer_lands(win, app, tmp_path,
                                                                                        monkeypatch):
    """The palette's prune-and-say, moved off the GUI thread: while the answer is out the row is still in
    Recent and the status bar names the check; the "missing" answer takes it off Recent and says so -- the
    author asked for it, so this one is pruned (Home only display-filters)."""
    gone, kept = _recent_files(tmp_path, "gone", "kept")
    spy = _StatSpy([gone])
    gate = threading.Event()
    spy.script = {gone: [(gate, False)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    row = next(cb for lbl, kind, cb in win._command_index() if kind == "recent" and "Reopen gone" in lbl)
    try:
        assert row() is None, "the palette row decided before its answer landed"
        _pump(app)
        assert spy.on_gui() == [] and gone in [e["path"] for e in prefs.recent()]
        assert "Reopening gone" in _said(win) and _CHECKING in _said(win), _said(win)
        gate.set()
        assert _pump_until(app, lambda: gone not in [e["path"] for e in prefs.recent()]), \
            "the vanished path was never taken off Recent"
    finally:
        gate.set()
    assert [e["path"] for e in prefs.recent()] == [kept], "the prune took more than the vanished path"
    assert _said(win) == f"No longer exists, so it was taken off Recent: {gone}", _said(win)
    assert opened == [] and spy.on_gui() == [] and getattr(win, "_reopen", None) is None


def test_a_reopen_picked_while_the_restore_checks_replaces_it(win, app, tmp_path, monkeypatch):
    """The author picks a Reopen row while the launch restore is still checking a dead share: the author's pick
    is what opens. The restore's late "there" opens nothing."""
    first, second = _recent_files(tmp_path, "first", "second")
    spy = _StatSpy([first, second])
    g1, g2 = threading.Event(), threading.Event()
    spy.script = {first: [(g1, True)], second: [(g2, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    try:
        assert win.restore_last_session() is True
        assert _pump_until(app, lambda: spy.count(first) == 1)
        next(cb for lbl, kind, cb in win._command_index() if kind == "recent" and "Reopen second" in lbl)()
        assert _pump_until(app, lambda: spy.count(second) == 1)
        g1.set()
        assert _pump_until(app, lambda: win._recent_alive.get(first) is True)
        _pump(app)
        assert opened == [], "the superseded restore opened its project over the author's pick"
        g2.set()
        assert _pump_until(app, lambda: opened)
    finally:
        g1.set()
        g2.set()
    assert opened == [(second, _MAIN)]


# ============================================================ R3: the warning lines read as text everywhere
_WARN = re.compile(r'color:\s*(#[0-9a-fA-F]{6});?["\']>⚠')


def _warn_inks(html):
    inks = _WARN.findall(html)
    assert inks, f"no warning line in {html!r}"
    return {i.lower() for i in inks}




def _histogram(img):
    """``{#rrggbb: pixel count}`` of a grab -- the whole picture, counted in C, not one pixelColor() per pixel."""
    img = img.convertToFormat(QImage.Format.Format_RGB32)
    raw = bytes(img.constBits())[:img.sizeInBytes()]
    counts = collections.Counter(raw[i:i + 4] for i in range(0, len(raw), 4))
    return {f"#{b[2]:02x}{b[1]:02x}{b[0]:02x}": n for b, n in counts.items()}


def _seen(win, label):
    """The label as the author sees it: the WINDOW rendered over the label's own rectangle, so the ground is
    whatever its parents paint under it, not the label's idea of its background."""
    assert label.isVisible() and label.width() > 0, f"premise: {label.objectName() or label} is on screen"
    origin = label.mapTo(win, QPoint(0, 0))
    img = win.grab(QRect(origin, label.size())).toImage()
    assert not img.isNull()
    return _histogram(img)


def _card(win, member, key):
    """Select a row and draw its Inspector card with ``_inspect`` -- the renderer a selection runs, and the one a
    theme switch re-runs (``_reinspect``). ``key`` None is the field's own row. The tree's signals are held for
    the selection: selecting the malformed row the author's way also mounts its FORM, and the form builder
    raises on a non-table entry (``entity.get``) before the card matters -- a separate, pre-existing defect."""
    item = win._member_items[member] if key is None else win._object_item(member, key)
    assert item is not None, f"no row {key!r} in {member}"
    win.tree.blockSignals(True)
    try:
        win.tree.setCurrentItem(item)
    finally:
        win.tree.blockSignals(False)
    win._inspect(item, win._payload(item), member)
    return win.insp_body.text()


_CARDS = {"row problem": "npc:0", "destination": "gateway:0", "malformed entry": "MALFORMED",
          "rows with a problem": None}


@pytest.fixture
def warned(win, app, tmp_path, monkeypatch):
    """A loose field whose rows raise every Inspector warning line, and a Home setup banner with an issue.
    Returns (member, {card name: row key})."""
    from ff9mapkit import health
    monkeypatch.setattr(health, "quick_issues", lambda: ["The game folder is not set"])
    assert win.open_field(_loose(tmp_path))
    doc = win._docs["GLEN"]
    doc.data["npc"].append("not-a-table")               # a malformed inline entry (the in-module smoke's probe)
    win.tree.blockSignals(True)
    win._refresh_objects("GLEN")
    win.tree.blockSignals(False)
    win._member_items["GLEN"].setExpanded(True)
    _pump(app)
    keys = dict(_CARDS, **{"malformed entry": f"npc:{len(doc.data['npc']) - 1}"})
    return "GLEN", keys


def test_every_warning_line_reads_as_text_on_its_ground_in_every_palette(win, app, warned):
    """The real number, per palette, per line: the ink read from the rich text it is written into, the ground
    read from the RENDERED window under the label (and checked against the token it comes from), the ratio
    >= 4.5. The ink is drawn -- pixels of it are on screen -- and no pixel of raw warn is. The palettes are
    switched LIVE, so each line is the one a theme switch leaves on screen."""
    member, keys = warned
    seen = {}
    for name in _PALETTES:
        win.retheme(pick_palette(name))
        d = derive(dict(THEMES[name]))
        ink, raw = d["warn_text"].lower(), d["warn"].lower()
        shown = []
        win.tabs.setCurrentWidget(win.map)               # a classic tab: the Inspector's pane is open
        _pump(app)
        for what, key in keys.items():
            html = _card(win, member, key)
            _pump(app)
            shown.append((what, html, _seen(win, win.insp_body)))
        win.tabs.setCurrentWidget(win._welcome_tab)
        _pump(app)
        win._home_setup.setVisible(True)                 # the guide may cover it; the banner's ink is the subject
        _pump(app)
        shown.append(("setup banner", win._home_setup.text(), _seen(win, win._home_setup)))
        for what, html, hist in shown:
            inks = _warn_inks(html)
            assert inks == {ink}, f"{name}: the {what} line is inked {inks}, not this palette's warn_text {ink}"
            ground = max(hist, key=hist.get)
            assert ground == d["bg"].lower(), f"{name}: the {what} sits on {ground}, not the page token {d['bg']}"
            r = _contrast(ink, ground)
            seen[(name, what)] = round(r, 2)
            assert r >= 4.5, f"{name}: the {what} line reads {r:.2f}:1 on {ground} (text floor 4.5)"
            assert hist.get(ink, 0) > 0, f"{name}: no pixel of the {what} line is drawn in {ink}"
            if raw != ink:
                assert hist.get(raw, 0) == 0, f"{name}: the {what} card still draws raw warn {raw}"
    assert {n for n, _w in seen} == set(THEMES) and len(seen) == len(THEMES) * (len(_CARDS) + 1), seen


@pytest.mark.parametrize("what", sorted(_CARDS))
def test_the_inspector_card_takes_the_new_warning_ink_on_a_live_theme_switch(win, app, warned, what):
    """The card is ONE rich-text label with its inks written in, so the sheet re-tints the label and not its
    spans: a theme switch must re-draw the card for the row already selected. Each warning line's card is
    selected in dark, then every other palette is applied live -- nothing re-selects the row."""
    member, keys = warned
    _card(win, member, keys[what])
    _pump(app)
    before = derive(dict(THEMES["dark"]))["warn_text"].lower()
    assert _warn_inks(win.insp_body.text()) == {before}, "premise: the card carries dark's warn_text"
    for name in _PALETTES:
        if name == "dark":
            continue
        win.retheme(pick_palette(name))
        want = derive(dict(THEMES[name]))["warn_text"].lower()
        assert _warn_inks(win.insp_body.text()) == {want}, \
            f"{name}: the {what} line kept the old palette's ink after a live theme switch"


def test_an_empty_inspector_grows_no_card_on_a_theme_switch(win, app, warned):
    """The re-draw is for a card ON SCREEN, and the Inspector's empty state is the authority on that, not the
    tree: opening a journey puts the empty state up (``_reset_inspector``) whatever row the tree last named. A
    theme switch must not grow that row's card in an Inspector the author sees as empty."""
    member, keys = warned
    _card(win, member, keys["row problem"])
    win._reset_inspector()
    assert win._insp_empty and win.tree.currentItem() is not None, "premise: the empty state, a row still current"
    text = win.insp_body.text()
    win.retheme(pick_palette("light"))
    assert win._insp_empty and win.insp_body.text() == text, "a theme switch drew a card nobody selected"

"""Shell Recent fences, batch 9 (GUI audit, the shell_recent lane): the launch restore and every Reopen ask a
worker thread, never the window's; the warning lines read as text in every palette.

* R1 -- ``restore_last_session`` (Reopen the last project on launch, on by default) stat'ed each Recent path on
  the GUI thread until one lived, so a Recent project on a dead network share froze the launch for the OS
  timeout, per dead entry. It spends Home's own stat worker now: an answer Home already brought back is taken,
  a question Home already has out is not asked twice, the status bar says which project is being checked, and
  the first one that is there opens on the GUI thread when its answer lands. A late answer is DROPPED -- and
  said -- when the author has gone on to something else meanwhile (opened or closed a project, moved to another
  tab, aimed Build & Deploy at a battle), but NOT when they only saved the journey's shared flags; it is HELD
  while a dialog or a menu is up, and the hold is said once. When nothing on the list can be found the status
  bar says so, and nothing is pruned. The open runs under the wait cursor main() used to hold around the whole
  restore (a Reopen the author picked gets none), and a project that fails to load is said on the status bar,
  not raised out of a queued slot.
* R2 -- ``_open_recent`` stat'ed its path on the GUI thread before opening or pruning, so the Ctrl-K palette's
  'Reopen X' rows froze on a dead share. Every caller -- the palette rows, Home's Recent rows, Home's lede Open,
  the launch restore -- now opens with no stat on the GUI thread: Home's two pass the answer their worker
  brought back, the palette asks a worker and opens (or prunes, and says so) when the answer lands. The palette
  never decides on an answer Home is holding, and a "missing" from a question older than the decision (asked for
  a superseded Home show, or out before the author picked the row) is asked again before anything is pruned.
* R3 -- the warning lines (Home's setup banner; the Inspector's malformed-entry line, its "N rows with a
  problem" line, its "destination not in this campaign" line, each per-row problem, and the campaign card's
  "unreachable from the entry" error line) wrote a raw status HUE as TEXT ink: warn read 3.89:1 on the page in
  light and 3.14:1 in solarized-light, error 3.40:1 on nord. They take the derived ``*_text`` rung now, which
  clears 4.5 on the ground each is drawn on in all 8 palettes -- measured on the card a LIVE theme switch
  leaves (the ink read from the rich text, the ground from the rendered pixels AND the token).
* The merged batch's review -- every way the author opens something (the toolbar's Open, a drop, New, a save)
  ends a waiting reopen, as Home's Recent rows already did: a failed or refused open changes nothing the stamp
  sees, and the reopen opened its project over the author's choice when its answer landed. The stamp's save leg
  (a save loaded with the Story State tab's own Browse) has its own teeth. A theme switch re-draws the card of a
  row with no field above it too (the campaign's own row, a journey row: dark's muted ink stayed, 1.90:1 on
  light's page), and a text-size change re-draws the card at all (its section headers kept the old px). The
  tree's right-click menu is freed once its action has run (one more per right-click lived for the session).
  Selecting a list row that is no table (``npc = ["foo"]``) shows the Editor's plain refusal instead of raising
  out of the selection.

Offscreen. Nothing here claims a width: the colour fences read hex and pixels (font-independent). Nothing reads
the developer's machine: every install lookup answers "no game" (``_no_real_install``, proven by
``test_no_test_here_finds_the_real_install``), the prefs store is the root conftest's per-test pin, the Recent
paths are tmp files, the stat seam is the shell module's own ``Path`` name swapped for a recording subclass
(the worker reaches it through the module name ``_recent_path_alive``), every project open a reopen makes is
an instance stub (the author's own opens are real projects under ``tmp_path``), the dialog is a plain QDialog
and the menu a plain QMenu, shown and closed in-test, and no prompt is opened (the shared-flags editor is the
instance seam ``_edit_shared_flags``). Widgets are drained deterministically (THE GC-CHILD LAW).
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
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMenu               # noqa: E402

from ff9mapkit import campaign, config, prefs                                    # noqa: E402
from ff9mapkit.editor.theme import THEMES, _contrast, derive, pick_palette       # noqa: E402
from ff9mapkit.workspace import anim, shell                                      # noqa: E402

_MAIN = threading.get_ident()
_CHECKING = "checking that it is still there"
_PALETTES = sorted(THEMES)
_DROPPED = "Did not reopen {}: you opened something else or changed tabs while it was being checked."
_HELD = "Reopening {} once the dialog or menu you have open is closed…"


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
    """THE GC-CHILD LAW's teardown half: every window, dialog and menu built here is parked by qt_drain."""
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


def _pump_for(app, secs):
    """Run the loop for ``secs`` of wall time: long enough for the hold's single-shot timer to fire."""
    end = time.monotonic() + secs
    while time.monotonic() < end:
        _pump(app, 1)
        time.sleep(0.01)


# ------------------------------------------------------------------------------------------ the stat seam
class _StatSpy:
    """Records every ``exists()`` on a watched path: which path, on which thread. A call OFF the GUI thread can be
    scripted to wait for a gate and answer a fixed value; a GUI-thread call never waits (if the code under test
    stats there, the fence must FAIL on the record, not hang on the gate). Past its script a call stats the REAL
    tmp file. The shape of batch 8's spy (test_workspace_shell_chrome_b8)."""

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
    """Real files on a tmp disk, recorded in the (pinned, per-test) prefs store, the first name most recent.
    Returns the paths of ``names``, in order, as prefs stores them."""
    for n in reversed(names):
        p = tmp_path / n / "campaign.toml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("", encoding="utf-8")
        prefs.add_recent(kind, p)
    stored = {Path(e["path"]).parent.name: e["path"] for e in prefs.recent()}
    return [stored[n] for n in names]


def _recent_paths():
    return [e["path"] for e in prefs.recent()]


def _stub_opens(win, monkeypatch, *, result=True):
    """Every project open the code under test makes: (path, thread). No project is really loaded."""
    opened = []
    for name in ("open_journey", "open_campaign", "open_field", "open_save"):
        monkeypatch.setattr(win, name, lambda p, **_k: opened.append((str(p), threading.get_ident())) or result)
    return opened


def _said(win):
    return win.statusBar().currentMessage()


def _reopen_waiting(win):
    return getattr(win, "_reopen", None) is not None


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


def _unreachable_campaign(tmp_path):
    """A campaign of two fields and no doors: GLADE is the entry, TRAIL cannot be reached from it."""
    root = tmp_path / "isle"
    root.mkdir()
    names = ("GLADE", "TRAIL")
    mem = [campaign.Member(100 + i, 30100 + i, nm, "borrow", 11, "", f"{nm}/{nm}.field.toml", False)
           for i, nm in enumerate(names)]
    plan = campaign.CampaignPlan(name="Isle", mod_folder="M", id_base=30100, flag_base=campaign.FIRST_SAFE_FLAG,
                                 flags_per_field=64, entry_name=names[0], entry_entrance=0,
                                 members=mem, edges=[], seams=[])
    (root / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    for i, nm in enumerate(names):
        (root / nm).mkdir()
        (root / nm / f"{nm}.field.toml").write_text(
            f'[field]\nid = {30100 + i}\nname = "{nm}"\narea = 11\n\n[player]\nspawn = [0, 0]\n',
            encoding="utf-8")
    return root / "campaign.toml"


_HUB = ('[hub]\nname = "TestHub"\nid = 4600\nborrow_bg = "N11_HUT"\n\n'
        '[[journey]]\nid = "intro"\nname = "Intro"\nentry = 4100\n')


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
    time, the project they are in is not swapped out from under them when the answer lands. The author's open is
    a REAL open (a loose field). It ENDS the reopen there and then (the merged batch's review: every open of the
    author's own does, so a failed one cannot leave it waiting -- below), and its own line replaces the
    "checking" one: the late answer, when it lands, finds no reopen and writes nothing over what the author's
    open said. (A reopen dropped by the stamp alone -- another tab, a battle, a save -- is still said:
    ``test_a_late_restore_never_takes_over_once_the_author_has_gone_on``.)"""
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
            _palette_click(win, "slow")
        assert _pump_until(app, lambda: spy.count(path) == 1)
        assert win.open_field(_loose(tmp_path)), "premise: the author opens a field of their own"
        assert not _reopen_waiting(win), "the author's own open did not end the waiting reopen"
        mine = _said(win)
        assert mine.startswith("GLEN") and _CHECKING not in mine, f"the 'checking' line outlived the open: {mine!r}"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(path) is True), "the late answer never landed"
        _pump(app)
    finally:
        gate.set()
    assert reopened == [], "a late answer opened the old project over the one the author had just opened"
    assert win._loose == "GLEN", "the author's field is no longer the one open"
    assert _said(win) == mine, f"the late answer wrote over what the author's open said: {_said(win)!r}"


def _save_json(tmp_path):
    """A save the Story State tab reads with no crypto: a Base64 ``gEventGlobal`` in a JSON profile."""
    import base64
    import json
    g = bytearray(2048)
    g[0], g[1] = 2500 & 0xFF, 2500 >> 8
    sj = tmp_path / "save.json"
    sj.write_text(json.dumps({"profile": {"gEventGlobal": base64.b64encode(bytes(g)).decode()}}), encoding="utf-8")
    return sj


@pytest.mark.parametrize("act", ["battle_tab", "battle_here", "another_tab", "save_here"])
def test_a_late_restore_never_takes_over_once_the_author_has_gone_on(win, app, tmp_path, monkeypatch, act):
    """Much of what an author opens is no project, and the stamp only knew projects. A battle opened on the
    Battle tab while the restore waited on a dead share re-aimed Build & Deploy (F9) at the battle; the late
    "there" then opened the old project -- F9 pointed away from the battle, and the window jumped to the Editor.
    Each way of going on is its own leg, so each part of the stamp has its own teeth:

    * ``battle_tab`` -- to the Battle tab, and a battle opened there (the review's probe);
    * ``battle_here`` -- the author was ON the Battle tab when the restore asked: only F9's aim changes;
    * ``another_tab`` -- the author moves to the World tab and opens nothing at all;
    * ``save_here`` -- the author was ON the Story State tab and loads a save with its own Browse: the tab's own
      load (not the shell's open_save), so only the save document's path changes (the merged batch's review:
      this leg of the stamp had no fence, and the suite stayed green with it removed)."""
    (path,) = _recent_files(tmp_path, "nas")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    battle = tmp_path / "boss" / "battle.toml"
    battle.parent.mkdir()
    battle.write_text('[battle]\nname = "Boss"\n', encoding="utf-8")
    if act in ("battle_here", "save_here"):
        win.tabs.setCurrentWidget(win.battle if act == "battle_here" else win.story_state)
        _pump(app)
    try:
        assert win.restore_last_session() is True
        assert _pump_until(app, lambda: spy.count(path) == 1)
        if act == "battle_tab":
            win.tabs.setCurrentWidget(win.battle)
        if act == "another_tab":
            win.tabs.setCurrentWidget(win.world_doc)
        elif act == "save_here":
            before = win._open_stamp()
            assert win.story_state.load(str(_save_json(tmp_path))), "premise: the tab loads the save"
            after = win._open_stamp()
            assert all(a is b for a, b in zip(before[0], after[0])) and before[1][0] == after[1][0], \
                "premise: only the save document's path changed (no project, no tab, no F9 aim)"
        else:
            win._on_battle_open(battle)                # the Battle tab's own open: no project, F9 re-aimed
            assert win.build_deploy.path.text() == str(battle), "premise: F9 is aimed at the battle"
        _pump(app)
        gate.set()
        assert _pump_until(app, lambda: not _reopen_waiting(win)), "the late answer was never judged"
        _pump(app)
    finally:
        gate.set()
    assert opened == [], f"{act}: the late restore opened its project over what the author went on to"
    assert _said(win) == _DROPPED.format("nas"), _said(win)


def test_saving_the_journeys_shared_flags_does_not_drop_a_waiting_reopen(win, app, tmp_path, monkeypatch):
    """The other way round: saving a journey's shared flags re-reads the journey manifest in place, and the stamp
    held the manifest object -- so a Reopen the author had picked was dropped, without a word, though they had
    opened and closed nothing. Driven through the real save (the flags editor is its instance seam): the reopen
    goes ahead."""
    (path,) = _recent_files(tmp_path, "asked")
    hub = tmp_path / "hub" / "journeys.toml"
    hub.parent.mkdir()
    hub.write_text(_HUB, encoding="utf-8")
    assert win.open_journey(hub), "premise: a journey is open"
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    monkeypatch.setattr(shell, "protected_reason", lambda p: None)
    monkeypatch.setattr(win, "_edit_shared_flags", lambda *a, **k: [{"name": "met_quina", "index": 12000}])
    opened = _stub_opens(win, monkeypatch)
    try:
        _palette_click(win, "asked")
        assert _pump_until(app, lambda: spy.count(path) == 1)
        before = win.manifest
        win.on_journey_shared_flags()
        assert win.manifest is not before and 'name = "met_quina"' in hub.read_text(encoding="utf-8"), \
            "premise: the save re-read the journey manifest"
        gate.set()
        assert _pump_until(app, lambda: opened), "a Reopen the author picked was dropped by a flags save"
    finally:
        gate.set()
    assert opened == [(path, _MAIN)]


@pytest.mark.parametrize("over", ["dialog", "menu"])
def test_a_reopen_waits_out_a_dialog_or_menu_the_author_has_open(win, app, tmp_path, monkeypatch, over):
    """Opened underneath a dialog the author is using (Open, New Field, Preferences), a project would change
    what that dialog then acts on -- and so it would under a right-click MENU, whose actions are bound to the
    rows of the project open when it was built (a popup is not modal, and only modals held it). The answer lands
    while one is up: nothing opens until it closes, then the reopen goes ahead (nothing was opened meanwhile).

    The hold looks again every 250 ms and is said ONCE: saying it on every look wrote over whatever the dialog
    put on the status bar a quarter-second later."""
    (path,) = _recent_files(tmp_path, "held")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    if over == "dialog":
        up = QDialog(win)
        up.setModal(True)
    else:
        up = QMenu(win)
        up.addAction("Rename")
    try:
        assert win.restore_last_session() is True
        assert _pump_until(app, lambda: spy.count(path) == 1)
        if over == "dialog":
            up.show()
            assert QApplication.activeModalWidget() is up, "premise: a modal dialog is up"
        else:
            up.popup(win.mapToGlobal(QPoint(40, 40)))
            _pump(app)
            assert QApplication.activePopupWidget() is up and QApplication.activeModalWidget() is None, \
                "premise: a menu is up, and nothing modal"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(path) is True), "the answer never landed"
        _pump_for(app, 3 * win._REOPEN_HOLD_MS / 1000)
        assert opened == [], f"the reopen opened a project underneath a {over} the author had open"
        assert _reopen_waiting(win), "the reopen was dropped instead of held"
        assert _said(win) == _HELD.format("held"), _said(win)
        win.statusBar().showMessage("Theme set to light.")        # what the dialog says while it is up
        _pump_for(app, 3 * win._REOPEN_HOLD_MS / 1000)
        assert _said(win) == "Theme set to light.", "the hold wrote its line over the dialog's on a later look"
        up.close()
        assert _pump_until(app, lambda: opened), f"the held reopen never went ahead once the {over} closed"
    finally:
        gate.set()
        up.close()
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
    assert _pump_until(app, lambda: not _reopen_waiting(win)), "the restore never finished"
    assert opened == [] and spy.on_gui() == []
    assert _said(win) == "Nothing reopened: none of your recent projects can be found right now.", _said(win)
    assert _recent_paths() == paths, "the launch restore pruned a path it could not reach"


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
    assert _pump_until(app, lambda: not _reopen_waiting(win) and "broken" in _said(win))
    assert _said(win) == "Could not reopen broken: not a campaign file", _said(win)
    assert QApplication.overrideCursor() is None


def test_an_empty_recent_list_restores_nothing_and_asks_nothing(win, app, monkeypatch):
    """The newcomer: nothing to reopen, nothing asked, nothing said."""
    spy = _StatSpy([])
    monkeypatch.setattr(shell, "Path", spy.path_class())
    assert prefs.recent() == []
    assert win.restore_last_session() is False
    assert not _reopen_waiting(win) and _CHECKING not in _said(win)


def test_the_authors_own_recent_open_cancels_the_restore_even_when_it_fails(win, app, tmp_path, monkeypatch):
    """The author clicks one of Home's Recent rows while the launch restore still waits on a dead share. Their
    open supersedes the restore -- even when it FAILS (a load error, or a No to the unsaved-edits question): a
    failed open changes nothing the stamp can see, so without the cancel the restore's late "there" opened its
    own project over the author's choice. And the restore's "checking" line goes with it."""
    slow, mine = _recent_files(tmp_path, "slow", "mine")
    spy = _StatSpy([slow, mine])
    gate = threading.Event()
    spy.script = {slow: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch, result=False)          # every open fails to load
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()                     # Home asks both; `mine` answers at once, `slow` is held
        assert _pump_until(app, lambda: win._recent_alive.get(mine) is True)
        assert win.restore_last_session() is True
        _pump(app)
        assert _reopen_waiting(win) and _CHECKING in _said(win), "premise: the restore waits on `slow`"
        _row_click(win, mine)                          # the author's own open -- which fails
        assert opened == [(mine, _MAIN)], f"premise: the author's open was attempted: {opened}"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(slow) is True), "the answer never landed"
        _pump(app)
    finally:
        gate.set()
    assert opened == [(mine, _MAIN)], "the restore opened its project after the author had chosen another"
    assert not _reopen_waiting(win) and _CHECKING not in _said(win), "the cancelled restore's line stayed up"


_BROKEN = {"campaign": ("campaign.toml", "[[member]\n"), "field": ("GLEN.field.toml", "[field\n"),
           "journey": ("journeys.toml", "[hub\n"), "drop": ("campaign.toml", "[[member]\n"),
           "save": ("gone.dat", None)}         # a save that is no longer there


@pytest.mark.parametrize("how", ["campaign", "field", "journey", "drop", "save", "refused"])
def test_every_open_of_the_authors_own_cancels_the_restore_even_when_it_fails(win, app, tmp_path, monkeypatch,
                                                                              how):
    """The rule Home's Recent rows already kept (the test above), at every other way the author opens: Campaign /
    Field / Journey > Open..., New, a dropped file, a save, and the drill-ins all reach the four openers or the
    drop. A failed open (a file that will not read) or a refused one (No to the unsaved-edits question) changes
    nothing the stamp sees -- not the project, not the tab, not F9 -- so before, the restore's late "there"
    opened its project over the failure, and the drop's verdict was left under a project the author never
    asked for. The author's open here is REAL (a broken file under tmp); the reopen's open is the stub
    (``_open_landed``) that records what the restore would have opened. ``save`` is made on the Story State tab
    (open_save moves there, which the stamp would see from anywhere else)."""
    (path,) = _recent_files(tmp_path, "nas")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    reopened = []
    monkeypatch.setattr(win, "_open_landed", lambda kind, p, name, *, busy: reopened.append(str(p)) or True)
    if how == "save":
        win.tabs.setCurrentWidget(win.story_state)
        _pump(app)
    if how != "refused":
        name, text = _BROKEN[how]
        bad = tmp_path / "mine" / name
        bad.parent.mkdir()
        if text is not None:
            bad.write_text(text, encoding="utf-8")
    try:
        assert win.restore_last_session() is True
        assert _pump_until(app, lambda: spy.count(path) == 1)
        assert _reopen_waiting(win) and _CHECKING in _said(win), "premise: the restore waits on `nas`"
        if how == "refused":
            monkeypatch.setattr(win, "_maybe_prompt_unsaved", lambda *a, **k: False)   # No to the question
            assert win.open_campaign(_unreachable_campaign(tmp_path)) is False
        elif how == "drop":
            assert win._open_dropped(bad) is False, "premise: the drop refuses a broken campaign.toml"
        else:
            assert {"campaign": win.open_campaign, "field": win.open_field, "journey": win.open_journey,
                    "save": win.open_save}[how](bad) is False, f"premise: the {how} open fails"
        gate.set()
        assert _pump_until(app, lambda: win._recent_alive.get(path) is True), "the answer never landed"
        _pump(app)
    finally:
        gate.set()
    assert reopened == [], f"{how}: the restore opened its project after the author's own open had failed"
    assert not _reopen_waiting(win) and _CHECKING not in _said(win), f"{how}: the cancelled restore's line stayed up"


# ============================================================== R2: every caller of _open_recent, off-thread
def _lede_click(win):
    win._lede_btn.click()


def _row_click(win, path=None):
    """Click a Home Recent row's link -- ``path``'s, or the first."""
    labs = [lab for lab in win._recent_box.findChildren(QLabel) if "<a " in lab.text().lower()
            and (path is None or lab.toolTip() == str(path))]
    if labs:
        labs[0].linkActivated.emit("open")


def _palette_click(win, name=None):
    """Pick a Ctrl-K 'Reopen X' row -- ``name``'s, or the first."""
    next(cb for lbl, kind, cb in win._command_index()
         if kind == "recent" and (name is None or lbl.startswith(f"Reopen {name} ")))()


@pytest.mark.parametrize("caller", ["palette", "home_row", "home_lede", "restore"])
def test_every_reopen_caller_checks_off_the_window_thread(win, app, tmp_path, monkeypatch, caller):
    """THE CALL-SITE LAW, per caller of _open_recent. Each is driven the way the author drives it, with the
    path's stat HELD: nothing is stat'ed on the GUI thread and nothing opens until the answer lands; then the
    path opens, on the GUI thread, once.

    The palette and restore legs are this lane's R2 fix (both failed against the code before it). The two Home
    legs passed before it too -- batch 8 already made Home open on its worker's answer: they stay as regression
    fences for the callers this lane re-wired, not as proof of the fix."""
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
        assert spy.on_gui() == [] and gone in _recent_paths()
        assert "Reopening gone" in _said(win) and _CHECKING in _said(win), _said(win)
        gate.set()
        assert _pump_until(app, lambda: gone not in _recent_paths()), "the vanished path was never taken off Recent"
    finally:
        gate.set()
    assert _recent_paths() == [kept], "the prune took more than the vanished path"
    assert _said(win) == f"No longer exists, so it was taken off Recent: {gone}", _said(win)
    assert opened == [] and spy.on_gui() == [] and not _reopen_waiting(win)


@pytest.mark.parametrize("held", ["there", "missing"])
def test_a_palette_reopen_never_decides_on_an_answer_home_is_holding(win, app, tmp_path, monkeypatch, held):
    """Home keeps its answers until it is next shown -- which may be hours. A palette Reopen that took them:

    * ``there`` -- the project was deleted since: "Open failed: [Errno 2] ..." and the dead row stayed on
      Recent (the code before this stat'ed at the click, pruned it and said "No longer exists");
    * ``missing`` -- the share is back since: the living project was taken off Recent, for good.

    So the palette always asks again, off the GUI thread, and decides on THAT answer."""
    (path,) = _recent_files(tmp_path, "proj")
    spy = _StatSpy([path])
    spy.script = {path: [(threading.Event(), held == "there")]}
    spy.script[path][0][0].set()
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    assert _pump_until(app, lambda: path in win._recent_alive), "Home's answer never landed"
    assert win._recent_alive[path] is (held == "there"), "premise: Home holds the answer under test"
    if held == "there":
        Path(path).unlink()                                    # deleted since Home's answer
    # held == "missing": the file was there all along (the share is back) -- the real stat says so
    win.tabs.setCurrentWidget(win.map)                         # the author moves on; Home keeps its answers
    _pump(app)
    _palette_click(win, "proj")
    assert _pump_until(app, lambda: not _reopen_waiting(win)), "the palette reopen never finished"
    assert spy.count(path) == 2 and spy.on_gui() == [], "the palette did not ask again, off the GUI thread"
    if held == "there":
        assert opened == [], "the palette opened a project deleted since Home's answer"
        assert path not in _recent_paths(), "the deleted project stayed on Recent"
        assert _said(win) == f"No longer exists, so it was taken off Recent: {path}", _said(win)
    else:
        assert opened == [(path, _MAIN)], "the palette did not open a project whose share is back"
        assert path in _recent_paths(), "a living project was pruned on an old 'missing'"


def test_a_palette_prune_never_trusts_a_question_asked_before_the_pick(win, app, tmp_path, monkeypatch):
    """Home asked about the path (its question still out) BEFORE the author picked Reopen; the palette does not
    ask twice, so it waits on that question. Its "missing" is from before the pick -- the share may have come
    back since -- and the prune is permanent: the path is asked again, and the fresh "there" opens it."""
    (path,) = _recent_files(tmp_path, "vpn")
    spy = _StatSpy([path])
    gate = threading.Event()
    spy.script = {path: [(gate, False)]}                       # the old question: "missing"; the file exists
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()                             # Home's question is out (held)
        assert _pump_until(app, lambda: spy.count(path) == 1)
        _palette_click(win, "vpn")
        _pump(app)
        assert spy.count(path) == 1, "premise: the pick does not ask while Home's question is out"
        gate.set()
        assert _pump_until(app, lambda: not _reopen_waiting(win)), "the palette reopen never finished"
    finally:
        gate.set()
    assert path in _recent_paths(), "a Recent project was pruned on a 'missing' asked before the pick"
    assert spy.count(path) == 2 and spy.on_gui() == [], "the path was not asked again, off the GUI thread"
    assert opened == [(path, _MAIN)], "the fresh 'there' did not open the project"


@pytest.mark.parametrize("asker", ["restore", "palette"])
def test_a_superseded_shows_late_missing_never_decides_a_reopen(win, app, tmp_path, monkeypatch, asker):
    """Home's own rule: a "missing" asked for a SUPERSEDED show is dropped and asked again (the share that timed
    out may be back). The reopen waiting on the same question took it anyway: the palette pruned a living
    project, the restore skipped the most recent project and opened an older one.

    * ``restore`` -- Home show 1 asks; show 2 does not ask again while the question is out; the restore waits
      on it (the review's sequence);
    * ``palette`` -- the author picks Reopen on Home (that pick asks), then Home is shown again (Hide the guide
      re-shows it): the answer is to a question asked AFTER the pick, so only the generation rule can catch it."""
    win.tabs.setCurrentWidget(win._welcome_tab)
    if asker == "palette":
        win._refresh_home_status()                             # Home shown while Recent is empty: it asks nothing
        _pump(app)
    slow, older = _recent_files(tmp_path, "slow", "older")
    spy = _StatSpy([slow, older])
    late, fresh = threading.Event(), threading.Event()
    spy.script = {slow: [(late, False), (fresh, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    opened = _stub_opens(win, monkeypatch)
    try:
        if asker == "restore":
            win._refresh_home_status()                         # show 1: asks `slow` (held) and `older`
            assert _pump_until(app, lambda: spy.count(slow) == 1 and win._recent_alive.get(older) is True)
            win._refresh_home_status()                         # show 2: `slow` is still out -- not asked again
            assert _pump_until(app, lambda: win._recent_alive.get(older) is True)
            assert win.restore_last_session() is True
        else:
            _palette_click(win, "slow")                        # the pick itself asks, in show 1's generation
            assert _pump_until(app, lambda: spy.count(slow) == 1)
            win._refresh_home_status()                         # Home shown again: `slow` is still out
        _pump(app)
        assert spy.count(slow) == 1 and opened == [], "premise: one question out, nothing opened"
        late.set()                                             # the superseded show's "missing" lands
        assert _pump_until(app, lambda: spy.count(slow) == 2), "the late 'missing' was not asked again"
        _pump(app)
        assert opened == [], f"{asker}: decided on a superseded 'missing': opened {opened}"
        assert slow in _recent_paths(), f"{asker}: a living project was pruned on a superseded 'missing'"
        fresh.set()
        assert _pump_until(app, lambda: opened), "the fresh 'there' never opened the project"
    finally:
        late.set()
        fresh.set()
    assert opened == [(slow, _MAIN)], f"{asker}: opened {opened}, not the most recent project"
    assert slow in _recent_paths() and spy.on_gui() == []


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
        _palette_click(win, "second")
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
    the selection: the subject is the card, not the form a selection also mounts (that the author's own
    selection of a malformed row raises nothing is fenced on its own, below)."""
    item = win._member_items[member] if key is None else win._object_item(member, key)
    assert item is not None, f"no row {key!r} in {member}"
    win.tree.blockSignals(True)
    try:
        win.tree.setCurrentItem(item)
    finally:
        win.tree.blockSignals(False)
    win._inspect(item, win._payload(item), member)
    return win.insp_body.text()


# card -> (member, row key, its ink token, the raw hue it replaced)
_CARDS = {"row problem": ("GLEN", "npc:0", "warn_text", "warn"),
          "destination": ("GLEN", "gateway:0", "warn_text", "warn"),
          "malformed entry": ("GLEN", "MALFORMED", "warn_text", "warn"),
          "rows with a problem": ("GLEN", None, "warn_text", "warn"),
          "unreachable": ("TRAIL", None, "error_text", "error")}
# The fixture draws in dark; dark comes LAST, so every leg -- dark's too -- is a real live switch.
_ROTATION = [n for n in _PALETTES if n != "dark"] + ["dark"]


def _warned_card(win, app, tmp_path, what):
    """Open the project whose row raises ``what``; returns (member, row key, ink token, raw hue)."""
    member, key, token, raw = _CARDS[what]
    if member == "TRAIL":
        assert win.open_campaign(_unreachable_campaign(tmp_path))
    else:
        assert win.open_field(_loose(tmp_path))
        doc = win._docs["GLEN"]
        doc.data["npc"].append("not-a-table")           # a malformed inline entry (the in-module smoke's probe)
        win.tree.blockSignals(True)
        win._refresh_objects("GLEN")
        win.tree.blockSignals(False)
        win._member_items["GLEN"].setExpanded(True)
        if key == "MALFORMED":
            key = f"npc:{len(doc.data['npc']) - 1}"
    _pump(app)
    return member, key, token, raw


def _reads_as_text(name, what, html, hist, d, token, raw_key):
    """One palette's verdict for one line: the real number, the ink drawn, the raw hue not."""
    ink, raw = d[token].lower(), d[raw_key].lower()
    inks = _warn_inks(html)
    assert inks == {ink}, f"{name}: the {what} line is inked {inks}, not this palette's {token} {ink}"
    ground = max(hist, key=hist.get)
    assert ground == d["bg"].lower(), f"{name}: the {what} sits on {ground}, not the page token {d['bg']}"
    r = _contrast(ink, ground)
    assert r >= 4.5, f"{name}: the {what} line reads {r:.2f}:1 on {ground} (text floor 4.5)"
    assert hist.get(ink, 0) > 0, f"{name}: no pixel of the {what} line is drawn in {ink}"
    if raw != ink:
        assert hist.get(raw, 0) == 0, f"{name}: the {what} card still draws the raw {raw_key} {raw}"
    return round(r, 2)


@pytest.mark.parametrize("what", sorted(_CARDS))
def test_every_inspector_warning_line_reads_as_text_after_a_live_theme_switch(win, app, tmp_path, what):
    """The card is drawn ONCE, in dark; then every palette is applied LIVE and nothing re-selects the row -- so
    what is measured is the card a theme switch leaves on screen. The card is one rich-text label with its inks
    written in, so the sheet re-tints the label and not its spans: the switch must re-draw it. Per palette: the
    ink read from the rich text, the ground read from the RENDERED window under the label (and checked against
    the token it comes from), the ratio >= 4.5, pixels of the ink drawn and none of the raw hue."""
    member, key, token, raw_key = _warned_card(win, app, tmp_path, what)
    win.tabs.setCurrentWidget(win.map)                   # a classic tab: the Inspector's pane is open
    _pump(app)
    _card(win, member, key)
    _pump(app)
    assert _warn_inks(win.insp_body.text()) == {derive(dict(THEMES["dark"]))[token].lower()}, \
        "premise: the card carries dark's ink"
    seen = {}
    for name in _ROTATION:
        win.retheme(pick_palette(name))
        _pump(app)
        seen[name] = _reads_as_text(name, what, win.insp_body.text(), _seen(win, win.insp_body),
                                    derive(dict(THEMES[name])), token, raw_key)
    assert set(seen) == set(THEMES), seen


def test_the_setup_banner_reads_as_text_after_a_live_theme_switch(win, app, monkeypatch):
    """Home's setup banner, the same way: drawn once, then each palette applied live with Home on screen (the
    re-render is _restyle_home's)."""
    from ff9mapkit import health
    monkeypatch.setattr(health, "quick_issues", lambda: ["The game folder is not set"])
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    _pump(app)
    seen = {}
    for name in _ROTATION:
        win.retheme(pick_palette(name))
        win._home_setup.setVisible(True)                 # the guide may cover it; the banner's ink is the subject
        _pump(app)
        seen[name] = _reads_as_text(name, "setup banner", win._home_setup.text(), _seen(win, win._home_setup),
                                    derive(dict(THEMES[name])), "warn_text", "warn")
    assert set(seen) == set(THEMES), seen


def test_an_empty_inspector_grows_no_card_on_a_theme_switch(win, app, tmp_path):
    """The re-draw is for a card ON SCREEN, and the Inspector's empty state is the authority on that, not the
    tree: opening a journey puts the empty state up (``_reset_inspector``) whatever row the tree last named. A
    theme switch must not grow that row's card in an Inspector the author sees as empty."""
    member, key, _token, _raw = _warned_card(win, app, tmp_path, "row problem")
    _card(win, member, key)
    win._reset_inspector()
    assert win._insp_empty and win.tree.currentItem() is not None, "premise: the empty state, a row still current"
    text = win.insp_body.text()
    win.retheme(pick_palette("light"))
    assert win._insp_empty and win.insp_body.text() == text, "a theme switch drew a card nobody selected"


# ============================================== the merged batch's review: the cards with no field above them
def _journey(win, tmp_path):
    hub = tmp_path / "hub" / "journeys.toml"
    hub.parent.mkdir()
    hub.write_text(_HUB, encoding="utf-8")
    assert win.open_journey(hub)


def _row_of(win, tmp_path, row):
    """Open the project that shows ``row`` and return its tree item: the campaign's own row, the journey hub's
    row, or a bare journey's field row."""
    if row == "campaign":
        assert win.open_campaign(_unreachable_campaign(tmp_path))
        return win._root_items[-1]
    _journey(win, tmp_path)
    hub = win._root_items[0]
    if row == "jset":
        return hub
    stack = [hub]
    while stack:
        it = stack.pop()
        if win._payload(it) and win._payload(it)[0] == row:
            return it
        stack += [it.child(i) for i in range(it.childCount())]
    raise AssertionError(f"no {row} row in the journey tree")


def _px(html):
    return sorted({int(n) for n in re.findall(r"font-size:\s*(\d+)px", html)})


@pytest.mark.parametrize("row", ["campaign", "jset", "jbare"])
def test_a_theme_switch_redraws_the_card_of_a_row_with_no_field_above_it(win, app, tmp_path, row):
    """The re-draw a theme switch makes (``_reinspect``) stopped at a row with no field above it, so the
    campaign's own card and every journey card kept the old palette's muted lines written into its rich text --
    dark's #a4acb5 read 1.90:1 on light's page. Selected the author's way (the tree's own signal), drawn in
    dark, then each palette applied LIVE with nothing re-selected: the card carries that palette's muted ink
    and not dark's."""
    item = _row_of(win, tmp_path, row)
    win.tree.setCurrentItem(item)
    _pump(app)
    dark = THEMES["dark"]["muted"].lower()
    assert not win._insp_empty and dark in win.insp_body.text().lower(), "premise: the card carries dark's ink"
    for name in _ROTATION:
        win.retheme(pick_palette(name))
        html = win.insp_body.text().lower()
        want = pick_palette(name)["muted"].lower()
        assert want in html, f"{row}: after {name} the card does not carry {name}'s muted {want}"
        if want != dark:
            assert dark not in html, f"{row}: after {name} the card still carries dark's muted {dark}"


@pytest.mark.parametrize("row", ["field", "campaign"])
def test_a_text_size_change_redraws_the_cards_section_headers(win, app, tmp_path, row):
    """The section headers' px is written into the card at the text dial: a text-size change re-drew nothing,
    so the headers stood at 12 px under a 150% dial until the row was selected again (and a theme switch then
    disagreed with the dial). Now the dial re-draws the card the way a theme switch does."""
    if row == "field":
        assert win.open_campaign(_unreachable_campaign(tmp_path))
        item = win._member_items["GLADE"]
    else:
        item = _row_of(win, tmp_path, row)
    win.tree.setCurrentItem(item)
    _pump(app)
    assert _px(win.insp_body.text()) == [shell.type_px("type_caption", 100)], \
        f"premise: the card has section headers at 100%: {win.insp_body.text()!r}"
    for pct in (150, 125, 100):
        win._apply_text_scale(pct)
        assert _px(win.insp_body.text()) == [shell.type_px("type_caption", pct)], \
            f"{row}: at {pct}% the card's headers are {_px(win.insp_body.text())} px"


# =================================================== the merged batch's review: the tree's menu, a malformed row
def test_an_answered_tree_menu_leaves_no_menu_under_the_window(win, app, tmp_path, monkeypatch):
    """Every right-click on a tree row built a ``QMenu`` child of the window and left it there for the session
    (GUI audit batch 9's K1, the class the canvases' menus were freed of). Three right-clicks -- one dismissed,
    one adding an NPC, one deleting it -- through the menu's exec seam (``Workspace._exec_menu``: the real menu
    is built and filled, only its popup is skipped): each answer lands, and once DeferredDelete has run none of
    the three menus is alive and the window holds no more direct menus than before."""
    import shiboken6
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMenu
    assert win.open_field(_loose(tmp_path))
    monkeypatch.setattr(win, "_confirm", lambda *a, **k: True)        # Yes to the delete's question
    before = len(win.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly))
    seen, bitten = [], []

    def bite():                                    # a real popup past the seam FAILS the test, never hangs it
        pop = QApplication.activePopupWidget()
        if pop is not None:
            bitten.append(pop)
            pop.close()
    dog = QTimer()
    dog.setInterval(300)
    dog.timeout.connect(bite)

    def right_click(item, pick):
        def exec_(menu, _pos):
            seen.append(menu)
            assert menu.parent() is win, "premise: the menu is the window's own child"
            return None if pick is None else next(a for a in menu.actions() if a.text().startswith(pick))
        win._exec_menu = exec_
        try:
            win._tree_menu(win.tree.visualItemRect(item).center())
        finally:
            del win._exec_menu
        _pump(app)
    win._member_items["GLEN"].setExpanded(True)
    group = win._object_item("GLEN", "npc", kind="group")
    group.setExpanded(True)
    win.tree.scrollToItem(group)
    _pump(app)
    n = len(win._docs["GLEN"].data["npc"])
    dog.start()
    try:
        right_click(group, None)
        assert len(win._docs["GLEN"].data["npc"]) == n, "a dismissed menu changed something"
        right_click(win._object_item("GLEN", "npc", kind="group"), "Add NPC")
        assert not bitten, "the tree's menu ran a real popup past its exec seam"
        assert len(win._docs["GLEN"].data["npc"]) == n + 1, "the chosen Add NPC did not land"
        new = win._object_item("GLEN", f"npc:{n}")
        win.tree.scrollToItem(new)
        _pump(app)
        right_click(new, "Delete NPC")
    finally:
        dog.stop()
    assert len(win._docs["GLEN"].data["npc"]) == n, "the chosen Delete NPC did not land"
    assert len(seen) == 3
    _pump(app)
    assert [shiboken6.isValid(m) for m in seen] == [False] * 3, "an answered tree menu is still alive"
    assert len(win.findChildren(QMenu, options=Qt.FindChildOption.FindDirectChildrenOnly)) == before


@pytest.mark.parametrize("where", ["file", "memory"])
def test_selecting_a_malformed_row_shows_a_refusal_and_raises_nothing(win, app, tmp_path, monkeypatch, where):
    """A list row that is no table -- ``npc = ["foo"]`` in the file, or the in-module smoke's in-memory
    'not-a-table' entry -- selected the author's way (the tree's own selection signal, on the Editor tab): the
    Inspector said '⚠ malformed entry (not a table)', and the Editor raised AttributeError ('str' object has no
    attribute 'get') out of the selection, its form half-mounted. Now the Editor says the same plainly -- no form,
    nothing raised (a slot's exception reaches ``sys.excepthook``, swapped here for a recorder)."""
    import sys
    raised = []
    monkeypatch.setattr(sys, "excepthook", lambda *a: raised.append(a[1]))
    if where == "file":
        d = tmp_path / "ODD"
        d.mkdir()
        f = d / "ODD.field.toml"
        f.write_text('npc = ["foo"]\n\n[field]\nid = 30997\nname = "ODD"\narea = 11\n\n'
                     '[player]\nspawn = [0, 0]\n', encoding="utf-8")
        assert win.open_field(f)
        member, key = "ODD", "npc:0"
    else:
        member, key, _t, _r = _warned_card(win, app, tmp_path, "malformed entry")
    win.tabs.setCurrentWidget(win.editor_page)
    win._member_items[member].setExpanded(True)
    item = win._object_item(member, key)
    assert item is not None, f"premise: the tree lists the malformed row {key}"
    win.tree.setCurrentItem(item)
    _pump(app)
    assert raised == [], f"the selection raised: {raised!r}"
    words = " ".join(lab.text() for lab in win.doc_host.findChildren(QLabel))
    assert "malformed entry (not a table)" in words and "NPC row is written as a str" in words, words
    assert win._save_ctx is None, "a form was mounted for a row that is no table"
    assert "malformed entry (not a table)" in win.insp_body.text()

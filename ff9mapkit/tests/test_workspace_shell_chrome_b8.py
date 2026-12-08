"""Shell chrome fences, batch 8 (GUI audit, the shell_chrome lane): Home's Recent list, Home under a live
restyle, the drift chip's reads and errors, and the toolbar's overflow.

* H1 -- each Home show stat'ed every Recent path on the GUI thread, up to TWICE (the lede's history rung, then
  the Recent rows), so one project on an offline NAS froze the window on every visit to Home. Each path is now
  stat'ed once per show on a worker thread; a row whose answer has not landed shows as checking (an hourglass
  in the type icon's slot, named for a screen reader); a path whose answer is "missing" drops out when it
  lands; and a late answer for a superseded show is dropped.
* H2 -- Home bakes the palette and the text dial into what it builds (the Recent rows' icon and muted ink, the
  setup banner's warning ink, the get-started step numbers' inline size), so a live theme or text-size change
  left Home in the old palette and size until the user left it and came back. A theme, text-size or density
  change re-renders Home when it is the tab on screen -- from the answers in hand, never a re-stat.
* H3 -- the drift chip re-parsed every unopened campaign member from disk on every typing pause, and hid
  every error: an unreadable member silently, a failure of the whole comparison behind a hidden chip. The
  live count reads unopened members through ``tomlcache.load_toml``; both failures are logged, once each.
* H4 -- at 150% text in a 1280px window, Info Hub, Search and Settings folded into the toolbar's overflow
  door, whose chevron painted about 2x3px. Search and the gear now ride a second toolbar as ONE item (a bar
  always shows its first item), on the same line, right of the main bar, even after an old one-bar layout
  is restored; the door's padding is zeroed, so its chevron paints at the icon's own size.

Offscreen. Nothing here claims a px width from a font: the colour fences read hex and pixels (font-
independent), the step-number fence compares the label's pixel size with ``style.type_px`` (a px number, not
a measurement of text), the chevron fence compares the door's painted ink with the same icon rendered on its
own, and the fold fence asserts visibility under a squeeze that is checked to be real (the main bar's door
is showing). The widths themselves were checked natively with ``tools/gui_snap.py`` at 100/125/150 x 1280.
Nothing reads the developer's machine: every install lookup answers "no game" (``_no_real_install``), the
prefs store is the root conftest's per-test pin, the Recent paths are tmp files, the stat seam is the shell
module's own ``Path`` name swapped for a recording subclass, and no prompt is opened.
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

from PySide6.QtCore import QCoreApplication, QEvent, Qt                          # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter                               # noqa: E402
from PySide6.QtWidgets import (QApplication, QLabel, QMainWindow, QPushButton, QToolBar,  # noqa: E402
                               QToolButton)

from ff9mapkit import config, prefs                                              # noqa: E402
from ff9mapkit.editor.theme import pick_palette                                  # noqa: E402
from ff9mapkit.workspace import anim, forms_qt, icons, shell                     # noqa: E402
from ff9mapkit.workspace.style import type_px                                    # noqa: E402

_MAIN = threading.get_ident()
_CHECKING = "Checking that this file is still there…"     # what an unchecked row says to a screen reader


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
                        gate.wait(5)
                        return answer
                return super().exists(*a, **k)
        return _SpyPath

    def on_gui(self):
        return [p for p, t in self.calls if t == _MAIN]

    def count(self, path):
        return sum(1 for p, _t in self.calls if p == str(path))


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
    reader -- and the lede still offers it (opening re-checks). When the answers land, a present path shows its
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
    accent = icons.pixmap("campaign", win.pal["accent"], 14).toImage()
    assert [ic.pixmap().toImage() == accent for ic in _recent_icons(win)] == [True], \
        "the present path wears its type icon again"
    assert win._lede_title.text() == "Pick up kept", "the lede moves past a path that turned out missing"
    assert {e["path"] for e in prefs.recent()} == {gone, kept}, "a missing path is display-filtered, never pruned"


def test_a_late_answer_for_a_superseded_show_is_dropped(win, app, tmp_path, monkeypatch):
    """Show 1 asks about a path; before it answers, Home is shown again (show 2). Show 2's answer lands first and
    says the path is there. Show 1's late "missing" must not knock the row off the page that show 2 drew."""
    (path,) = _recent_files(tmp_path, "slow")
    spy = _StatSpy([path])
    late, fresh = threading.Event(), threading.Event()
    spy.script = {path: [(late, False), (fresh, True)]}
    monkeypatch.setattr(shell, "Path", spy.path_class())
    win.tabs.setCurrentWidget(win._welcome_tab)
    try:
        win._refresh_home_status()                          # show 1: its worker takes the `late` step
        assert _pump_until(app, lambda: spy.count(path) == 1)
        win._refresh_home_status()                          # show 2: its worker takes the `fresh` step
        assert _pump_until(app, lambda: spy.count(path) == 2)
        fresh.set()
        assert _pump_until(app, lambda: not _checking(win, path)), "show 2's answer never landed"
        late.set()
        time.sleep(0.2)                                     # let show 1's worker return and post its answer
        _pump(app, 8)
    finally:
        late.set()
        fresh.set()
    assert str(path) in _recent_labels(win), "a superseded show's late answer removed a row the newer show kept"
    assert win._recent_alive == {str(path): True}


# ------------------------------------------------------------------------------- H2: Home under a live restyle
def _row_html(w, path):
    return _recent_labels(w)[str(path)].text().lower()


def test_home_rows_and_banner_take_a_live_theme_change_while_home_is_on_screen(win, app, tmp_path):
    """Preferences previews a theme over Home. The Recent row's muted ink is inline HTML and its type icon a
    tinted pixmap, the banner's warning ink inline HTML: none of them hears the sheet, so they must be rebuilt.
    From the answers in hand: a restyle must not drop the row back to checking (that would flash on every pick)."""
    (path,) = _recent_files(tmp_path, "themed")
    dark, light = pick_palette("dark"), pick_palette("light")
    assert dark["muted"].lower() != light["muted"].lower() and dark["accent"].lower() != light["accent"].lower()
    win.tabs.setCurrentWidget(win._welcome_tab)
    win._refresh_home_status()
    assert _pump_until(app, lambda: not _checking(win, path))
    assert dark["muted"].lower() in _row_html(win, path), "premise: the row carries the dark muted ink"
    win.retheme(light)
    _pump(app)
    assert light["muted"].lower() in _row_html(win, path) and dark["muted"].lower() not in _row_html(win, path), \
        "the Recent row kept the old palette's ink after a live theme change"
    accent = icons.pixmap("campaign", light["accent"], 14).toImage()
    assert [ic.pixmap().toImage() == accent for ic in _recent_icons(win)] == [True], \
        "the Recent row's type icon kept the old accent"
    assert light["warn"].lower() in win._home_setup.text().lower(), \
        "the setup banner kept the old palette's warning ink"
    assert not _checking(win, path), "a restyle re-stat'ed: every row flashes back to checking on a theme pick"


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
def _drift_stub(tmp_path, members, docs=None):
    """The slice of a Workspace that _drift_files reads: a campaign target, its member map and the open docs."""
    camp = tmp_path / "campaign.toml"
    camp.write_text('[campaign]\nname = "C"\n', encoding="utf-8")
    stub = SimpleNamespace(plan=object(), campaign_path=camp, member_paths=members, _docs=docs or {},
                           _deploy_target=lambda: str(camp))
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


def test_a_member_the_chip_cannot_read_is_logged_once(tmp_path, caplog):
    """An unreadable member is left out of the count -- and SAID, once, not on every typing pause."""
    bad = tmp_path / "bad.field.toml"
    bad.write_text("[field\nname = ", encoding="utf-8")
    stub = _drift_stub(tmp_path, {"BAD": str(bad)})
    caplog.set_level(logging.WARNING, logger=shell.__name__)
    for _ in range(3):
        assert "BAD" not in shell.Workspace._drift_files(stub)
    hits = [r for r in caplog.records if str(bad) in r.getMessage()]
    assert len(hits) == 1, f"an unreadable member must be logged exactly once, got {len(hits)}"
    assert hits[0].levelno == logging.WARNING


def test_a_drift_comparison_that_fails_is_logged_not_hidden(caplog):
    """The chip swallowed EVERY exception and hid itself: a bug in the comparison looked exactly like "never
    deployed". It still hides (a diagnostic never breaks the UI), but the failure is logged with its traceback."""
    class _Chip:
        visible = True

        def setVisible(self, on):
            self.visible = on

    def boom():
        raise RuntimeError("snapshot unreadable")
    stub = SimpleNamespace(drift_chip=_Chip(), _drift_changes=boom)
    stub._drift_log_once = MethodType(shell.Workspace._drift_log_once, stub)
    caplog.set_level(logging.WARNING, logger=shell.__name__)
    shell.Workspace._refresh_drift_chip(stub)
    shell.Workspace._refresh_drift_chip(stub)
    assert stub.drift_chip.visible is False, "a failed comparison still hides the chip rather than lying"
    hits = [r for r in caplog.records if r.exc_info and "snapshot unreadable" in str(r.exc_info[1])]
    assert len(hits) == 1, f"the swallowed failure must be logged once, with its traceback (got {len(hits)})"


# ---------------------------------------------------------------------------------------- H4: the toolbar
def _door(w):
    return w._toolbar.findChild(QToolButton, "qt_toolbar_ext_button")


def _search(w):
    return w.findChild(QPushButton, "search")


@pytest.mark.parametrize("squeeze", ["narrow", "dial150"])
def test_search_and_the_gear_never_fold_into_the_overflow(win, app, squeeze):
    """Squeezed (a 720px window, or 150% text), the bar folds its tail into the door. Search and the gear are
    no longer its tail: they ride the pinned bar, as its one item, so they stay on screen."""
    if squeeze == "narrow":
        win.resize(720, 600)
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
    win.resize(720, 600)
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

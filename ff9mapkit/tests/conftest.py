"""Shared test fixtures for the ``tests/`` tree.

The per-user config store (prefs.json, update_check.json) is isolated one level UP, by the autouse
``_isolate_user_config`` in ``ff9mapkit/conftest.py`` -- it guards the one seam every config file resolves
through and covers ``blender/tests/`` too. What lives here: ``qt_drain``, whose users (and whose parked-widget
keep-alive) are all in this tree; the ``slow_leg`` marker (its registry: ``_slow_leg.py``); and ``seam_watchdog``,
opt-in by name, which turns a dialog or menu that runs modally past a fence's instance seam into a named FAIL
instead of a silent hang (its census: ``test_seam_watchdog_b9.py``).
"""

import functools
import os
import time

import pytest

from ._slow_leg import MARKER_HELP, is_slow_leg


def pytest_configure(config):
    config.addinivalue_line("markers", MARKER_HELP)
    # BattlePatch.txt is spelled for the engine that reads it, and by default the emitter asks the REAL install's
    # engine DLL which that is. A test must not change answer with the Memoria release on the machine running it:
    # pin the older spelling (the bytes every golden was cut from). test_battlepatch_dialect.py covers the rest.
    os.environ.setdefault("FF9MAPKIT_BATTLEPATCH", "mask")


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    """Mark the slow legs (``_slow_leg.py``) at collection -- tryfirst, so the mark is on every item BEFORE pytest's own
    ``-m`` deselection reads it (after it, ``-m "not slow_leg"`` would keep everything and say nothing)."""
    for item in items:
        name = getattr(item, "originalname", None) or item.name.split("[")[0]
        if is_slow_leg(item.path.name, name, getattr(item, "fixturenames", ())):
            item.add_marker(pytest.mark.slow_leg)


@pytest.fixture()
def qt_drain():
    """Deterministically destroy a test's leftover top-level Qt widgets (close + deleteLater +
    drain the deferred deletions). THE GC-CHILD LAW's teardown half: leaving a whole
    view->scene->items graph to a FORCED garbage-collection pass (pytest's unraisable plugin
    runs gc_collect_harder) can double-free in shiboken (VERSION-independent — the root cause
    is the parentItem() ownership flip, studies/pyside-gc-crash/NOTES.md): order-random wrapper
    finalization over an already-dead C++ graph. Qt's own deleteLater path destroys the graph
    with the wrappers still alive, which shiboken handles correctly. Use as an autouse
    per-module teardown ONLY in modules that build widgets per test — never where a
    module-scoped fixture caches one (test_coop_tab's Workspace would die mid-module)."""
    def drain():
        import sys
        qtw = sys.modules.get("PySide6.QtWidgets")
        if qtw is None:
            return
        app = qtw.QApplication.instance()
        if app is None:
            return
        # PARK, do not destroy: destroying (deleteLater OR letting GC take the graph) leaves
        # wrapper finalization order to chance, and shiboken intermittently
        # double-frees there (~1 in 5 suite runs, measured, with every ownership fix in
        # place; gc.freeze made it WORSE — frozen wrappers still finalize at shutdown).
        # Keeping the widgets ALIVE in a process-global list means no Qt C++ graph ever dies
        # under GC: hidden windows idle at ~0 cost and the OS reclaims everything at process
        # end. A bounded leak in a TEST process, traded for a deterministic suite.
        #
        # ...but a parked widget is a LIVE widget, and its armed QTimers fire in whichever
        # LATER test next runs an event loop. Measured: a parked Workspace's 3s thumb-release
        # single-shot fired ~40 tests after its own test ended and spawned a worker thread that
        # imported numpy under a victim test's `pytest.approx` ("partially initialized module").
        # So every timer in every top-level graph is stopped before (and after) parking — a
        # parked widget may keep its C++ graph, never its agenda.
        qtc = sys.modules.get("PySide6.QtCore")
        for w in qtw.QApplication.topLevelWidgets():
            try:
                for t in w.findChildren(qtc.QTimer):
                    t.stop()
            except RuntimeError:                   # a wrapper whose C++ side already went
                pass
            if w not in _QT_PARKED:
                w.hide()
                _QT_PARKED.append(w)
        app.processEvents()
    return drain


_QT_PARKED = []                                    # keep-alive: see qt_drain


# ======================================================================== the seam watchdog
SEAM_WATCHDOG_TICK_MS = 100     # how often it looks
SEAM_WATCHDOG_TICKS = 3         # an exec loop may hold the same dialog or menu for this many looks in a row...
SEAM_WATCHDOG_GRACE_MS = 250    # ...and this long since the first of them, before the watchdog closes it
# BOTH, because neither clock alone is honest: Windows' native timers can deliver two looks ~25 ms apart (a
# count alone closes a dialog a test answers 150 ms in), and a stalled GUI thread lets wall time run on with no
# look at all (a clock alone closes one the stall kept the test's own answer from reaching).


class SeamWatchdog:
    """What :func:`seam_watchdog` closed: ``seen`` holds one plain description per dialog or menu."""

    def __init__(self):
        self.seen = []
        self.reported = False
        self._held = {}              # C++ address -> (looks in a row an exec loop has held it, first look's time)

    def looks(self, w):
        """How many looks in a row an exec loop has held ``w`` (0: not held, or just closed)."""
        import shiboken6
        return self._held.get(shiboken6.getCppPointer(w)[0], (0, 0.0))[0]

    def tick(self):
        """One look. It runs NO code of the widget's: it only reads what is up and hands a held one to
        :meth:`_close` through the event loop. A close path that opens a prompt of its own (``reject()`` ->
        ``closeEvent`` -> "Stop it?") runs that prompt's exec loop inside whatever slot started it, and Qt never
        re-enters a timer whose slot is still running -- so a close made HERE would blind the watchdog to the
        one prompt that then waits forever. Deferred, the tick has returned and the next look sees it."""
        import shiboken6
        from PySide6.QtCore import QThread, QTimer
        from PySide6.QtWidgets import QApplication
        if QThread.currentThread().loopLevel() < 1:
            # No exec loop is running: the test itself is pumping events, so nothing here can wait forever
            # (a modal it put up on purpose is its own business).
            self._held.clear()
            return
        now = time.monotonic()
        up = {}
        for w in (QApplication.activePopupWidget(), QApplication.activeModalWidget()):
            if w is not None:        # keyed by the C++ object: a static dialog's Python wrapper may be re-made
                up[shiboken6.getCppPointer(w)[0]] = w
        held = {}
        for k in up:
            n, since = self._held.get(k, (0, now))
            held[k] = (n + 1, since)
        self._held = held
        for k, w in up.items():
            n, since = held[k]
            if n < SEAM_WATCHDOG_TICKS or (now - since) * 1000 < SEAM_WATCHDOG_GRACE_MS:
                continue                 # a real exec answered from the event loop gets its moment
            del self._held[k]
            # Recorded NOW, by class alone (nothing of the widget's runs here): whatever its close path does
            # next, the test fails. _close fills in its words.
            self.seen.append(type(w).__name__)
            QTimer.singleShot(0, functools.partial(self._close, w, len(self.seen) - 1))

    def _close(self, w, at):
        """End the exec loop that holds ``w`` -- run from the event loop, never inside :meth:`tick`. Its words
        are read first under a guard (a widget whose text cannot be read is still named, by class, and still
        closed); then it is rejected (a dialog) or closed (a menu, anything else): the widget's own close path,
        and a prompt THAT opens is the next look's to close. One that refused to close is hidden through its
        Qt class's own ``setVisible`` (an override cannot refuse that), which ends the loop holding it."""
        import shiboken6
        from PySide6.QtWidgets import QDialog
        if not shiboken6.isValid(w):
            return
        try:
            self.seen[at] = _describe_modal(w)
        except Exception as exc:                    # noqa: BLE001 -- the close below must happen regardless
            self.seen[at] = f"{type(w).__name__} (its words could not be read: {type(exc).__name__})"
        try:
            if w.isVisible():
                if isinstance(w, QDialog):
                    w.reject()
                else:
                    w.close()            # a QMenu's exec returns None; any other modal widget closes
        finally:
            if shiboken6.isValid(w) and w.isVisible():
                _qt_class(w).setVisible(w, False)

    def report(self, also=None):
        said = (f"a dialog or menu ran MODALLY past the seam this fence answers it through -- a nested event loop "
                f"nothing in the test would ever end, so without the watchdog the run would have hung with no "
                f"output. The watchdog closed: {'; '.join(self.seen)}. A call site stopped spending its seam "
                f"(_exec_dialog, _exec_menu, _run_dialog, or a prompt seam such as _ask_*), the fence stopped "
                f"stubbing it, or a poll that answers a real exec missed it.")
        if also is not None:
            first = (str(also).strip().splitlines() or [""])[0][:200]
            said += f" (The test's own failure, most likely a consequence: {type(also).__name__}: {first})"
        return said


def _qt_class(w):
    """The first Qt class in ``w``'s ancestry: calling ITS method on a Python subclass runs Qt's own
    implementation, past any override."""
    return next(c for c in type(w).__mro__ if c.__module__.startswith("PySide6."))


def _describe_modal(w):
    """``QInputDialog titled 'Gateway target' saying 'Destination field id ...'`` -- the class and its words."""
    from PySide6.QtWidgets import QInputDialog, QLabel, QMenu, QMessageBox, QProgressDialog

    def short(s):
        s = " ".join(str(s).split())
        return s if len(s) <= 80 else s[:77] + "..."
    title = w.title() if isinstance(w, QMenu) else w.windowTitle()
    bits = [type(w).__name__]
    if title:
        bits.append(f"titled {short(title)!r}")
    if isinstance(w, QMenu):
        acts = [short(a.text()) for a in w.actions() if not a.isSeparator() and a.text()]
        bits.append("offering " + (", ".join(repr(a) for a in acts) if acts else "nothing"))
    else:
        if isinstance(w, (QInputDialog, QProgressDialog)):
            words = [w.labelText()]
        elif isinstance(w, QMessageBox):
            words = [w.text()]
        else:
            words = [lab.text() for lab in w.findChildren(QLabel) if lab.text()][:2]
        words = [short(t) for t in words if t]
        if words:
            bits.append("saying " + " / ".join(repr(t) for t in words))
    return " ".join(bits)


_QT_APP_KEEP = []                                  # a QApplication the watchdog had to make, kept alive


@pytest.fixture()
def seam_watchdog(request):
    """THE SEAM WATCHDOG -- opt in by name. A fence that answers a dialog or a menu through an instance seam
    (``_exec_dialog``, ``_exec_menu``, ``_run_dialog``: the real widget is built, the stub answers it, no exec
    runs) would HANG the run with no output the day a call site stops spending that seam: the real
    ``QDialog.exec`` / ``QMenu.exec`` then waits for a key forever under offscreen, and pytest-timeout is not
    installed. While this fixture is up, a repeating timer looks every ``SEAM_WATCHDOG_TICK_MS``; the active
    modal dialog or popup menu that an exec loop has held for ``SEAM_WATCHDOG_TICKS`` looks in a row and
    ``SEAM_WATCHDOG_GRACE_MS`` is recorded and closed (a dialog rejected, a menu closed, either hidden if it
    refuses, so the exec returns), and the test FAILS naming its class and words -- in the call phase (the
    hook below), or at teardown for one closed after it (a fixture's own teardown that execs). The close runs
    from the event loop, never inside the look, so a close path that opens a prompt of its own ("Stop it?")
    has that prompt closed and named too.

    It acts only inside an exec loop, never on a modal a test shows and pumps itself (that cannot hang), and
    the grace of a few looks lets a real exec the test answers from the event loop
    (``QTimer.singleShot(0, d.accept)``) answer. Request it in every test that stubs one of those seams, and in
    every test that answers a REAL exec from a QTimer (a poll that gives up leaves the exec waiting forever) --
    directly, or through an autouse fixture in the module; a module that spends it anywhere covers its
    prompt-level seams (``_ask_*``, ``_confirm*``, ``*_menu`` ...) too. ``tests/test_seam_watchdog_b9.py`` scans
    this tree and fails on a test that does not. Its platform is the module's own (each sets
    ``QT_QPA_PLATFORM`` before Qt starts): it uses the module's ``app`` fixture when there is one and makes a
    QApplication only when none exists."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    try:
        request.getfixturevalue("app")
    except pytest.FixtureLookupError:
        pass
    if QApplication.instance() is None:
        _QT_APP_KEEP.append(QApplication([]))
    dog = SeamWatchdog()
    timer = QTimer()
    timer.setInterval(SEAM_WATCHDOG_TICK_MS)
    timer.timeout.connect(dog.tick)
    timer.start()
    try:
        yield dog
    finally:
        timer.stop()
    if dog.seen and not dog.reported:              # closed after the call phase (a fixture's teardown)
        dog.reported = True
        pytest.fail(dog.report(), pytrace=False)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """A test that requested :func:`seam_watchdog` FAILS (call phase) when the watchdog closed anything,
    naming it -- ahead of whatever the test's own asserts then said about a dialog that answered Cancel.
    Every other test passes straight through."""
    dog = getattr(item, "funcargs", {}).get("seam_watchdog")
    if not isinstance(dog, SeamWatchdog):
        return (yield)
    try:
        res = yield
    except (KeyboardInterrupt, SystemExit, pytest.exit.Exception):
        raise
    except BaseException as exc:
        if dog.seen:
            dog.reported = True
            raise pytest.fail.Exception(dog.report(also=exc), pytrace=False) from exc
        raise
    if dog.seen:
        dog.reported = True
        pytest.fail(dog.report(), pytrace=False)
    return res

"""Shared test fixtures for the ``tests/`` tree.

The per-user config store (prefs.json, update_check.json) is isolated one level UP, by the autouse
``_isolate_user_config`` in ``ff9mapkit/conftest.py`` -- it guards the one seam every config file resolves
through and covers ``blender/tests/`` too. What lives here: ``qt_drain``, whose users (and whose parked-widget
keep-alive) are all in this tree, and the ``slow_leg`` marker (its registry: ``_slow_leg.py``).
"""

import os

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

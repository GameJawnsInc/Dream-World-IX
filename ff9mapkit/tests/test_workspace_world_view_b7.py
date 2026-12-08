"""World-tab GUI fixes, batch 7 (``workspace/worldview3d.py``, ``worlddoc.py``, ``worldlandmark.py``,
``worldforest.py``): a reload keeps the 3D map up behind a chip and holds its clicks, a landmass is named from the
keyboard and from a button, the landmark card's field list follows every facts read, the view's GL objects are freed
with their context current, the scan's folder reads leave the window's thread and a refused one lands in the error
guide, and the QProcess runner leaves the shipped package for a test and lab helper.

The review's follow-ups: a key typed inside an id lands where the caret is (only a changed list is rebuilt), the
reload chip carries no tooltip the mouse cannot reach, a blank world's status is never read on the window's thread
(the summary and Show in game take the scan's read, or say why not), and the shutdown frees the GL objects when its
job loop raises too.

Hermetic: every install is a tmp tree (``_no_real_install`` closes the real-install fall-through), every WorldDoc pins
its game path and its drafts root, the stock grid is a seam returning nothing, workers are held (the module's own
``threading`` name swapped, never the stdlib's Thread) or waited on. No GL context offscreen: the 3D fences drive the
real view class through Qt's event delivery and stand stubs in only for the context and the GL scene; the one that
needs a real context skips with its reason here."""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")
np = pytest.importorskip("numpy")

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, Signal          # noqa: E402
from PySide6.QtGui import QKeyEvent                                     # noqa: E402
from PySide6.QtWidgets import QApplication                              # noqa: E402

from ff9mapkit.editor.theme import pick_palette                         # noqa: E402
from ff9mapkit.world import render as R                                 # noqa: E402
from ff9mapkit.workspace import worlddoc as WD                          # noqa: E402
from ff9mapkit.workspace import worldscan                               # noqa: E402
from ff9mapkit.workspace import worldview3d as V                        # noqa: E402

from .test_worlddoc import _fake_game                                   # noqa: E402
from .test_worldforest import _no_real_install  # noqa: E402,F401  (autouse: no real install)
from .test_worldview3d import GROUND, _mouse                            # noqa: E402

PAL = pick_palette("dark")
KIT = Path(__file__).resolve().parents[1]                               # <repo>/ff9mapkit
REPO = KIT.parent


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_stock(monkeypatch):
    """The stock grid is a seam: no bundle read, no cache written (the developer's cache is never consulted)."""
    monkeypatch.setattr(worldscan, "stock_context", lambda game, **_k: None)


def _doc(game, tmp_path, **kw):
    return WD.WorldDoc(PAL, game_path_fn=lambda explicit=None: game, drafts_root=tmp_path / "drafts", **kw)


def _key(w, key):
    QApplication.sendEvent(w, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))


class _Held:
    """A thread, held: the worker runs only when the test says its read lands."""
    started = None

    def __init__(self, target=None, args=(), kwargs=None, **_kw):
        self.go = lambda: target(*args, **(kwargs or {}))

    def start(self):
        _Held.started.append(self.go)


def _hold_threads(monkeypatch, module=V):
    """Hold the threads ``module`` starts, and only those: its own ``threading`` name is swapped, never the stdlib's
    Thread. ``monkeypatch.setattr(V.threading, "Thread", ...)`` replaced threading.Thread for the whole process (V's
    ``threading`` IS the one stdlib module), so any thread anything started meanwhile was held and never ran, and
    ``started.pop(0)`` assumed the panel's worker was the first thread started anywhere (the module-global patch
    trap)."""
    _Held.started = []
    monkeypatch.setattr(module, "threading", SimpleNamespace(Thread=_Held))


# ---------------------------------------------------------------- V1: a reload keeps the map up and holds its clicks
def _drawn_panel(monkeypatch):
    """A panel whose first map is up: the real view class, a ground it can pick on, a camera looking at it."""
    monkeypatch.setattr(V, "gl_available", lambda: True)
    panel = V.WorldView3DPanel(PAL)
    got = []
    panel.picked.connect(got.append)
    first = V.pack([GROUND])
    panel._finish(first, {}, None)
    view = panel.view
    view.resize(320, 200)
    view.camera = V.OrbitCamera(target=(30.0, 0.0, -30.0), yaw=10.0, pitch=40.0, dist=80.0)
    return panel, view, first, got


def _click(view):
    _mouse(view, "press", (160, 120))
    _mouse(view, "release", (160, 120))


def test_a_reload_keeps_the_drawn_map_up_and_a_chip_says_it_is_being_redrawn(app, monkeypatch):
    """Every Accept, Undo, draw switch and rescan reloaded the 3D page behind "Loading the map... About five seconds"
    (GUI audit :216). The map drawn stays up for a reload, the chip over its corner says so, and when the new map lands
    it replaces the old in place and the chip goes."""
    panel, view, first, _got = _drawn_panel(monkeypatch)
    assert panel.drawn() and panel.reload_chip.isHidden()             # (anti-vacuity: a map up, no chip yet)
    nxt = V.pack([GROUND, ("Object", np.array([[20.0, 9.0, -40.0], [40.0, 9.0, -40.0], [30.0, 9.0, -20.0]]),
                           np.zeros((3, 2)), np.array([(0, 2, 1)]))])
    monkeypatch.setattr(V, "load_scene", lambda site, **_k: (nxt, {}))
    _hold_threads(monkeypatch)
    site = R.RenderSite(cells=((0, 0),), game=None)
    assert panel.load(site) is True and len(_Held.started) == 1
    assert panel._stack.currentWidget() is view and view.packed is first, "the reload blanked the map it had"
    assert panel.reloading() and not panel.reload_chip.isHidden()
    assert "Redrawing the map" in panel.reload_chip.text() and "pick nothing" in panel.reload_chip.text()
    _Held.started.pop(0)()                                            # the new map lands
    assert view.packed is nxt and panel._stack.currentWidget() is view
    assert not panel.reloading() and panel.reload_chip.isHidden()


def test_the_first_load_still_says_it_is_loading(app, monkeypatch):
    """Nothing is drawn before the first load: that one keeps its page (no chip over an empty view)."""
    monkeypatch.setattr(V, "gl_available", lambda: True)
    _hold_threads(monkeypatch)
    panel = V.WorldView3DPanel(PAL)
    panel.load(R.RenderSite(cells=((0, 0),), game=None))
    assert panel._stack.currentWidget() is panel._status and "Loading the map" in panel.status_text()
    assert panel.reload_chip.isHidden() and not panel.reloading()


def test_a_click_during_a_reload_picks_nothing_and_one_after_it_lands_picks(app, monkeypatch):
    """The drawn map is the old scene and the panel's site already the new one: a pick then read its point against
    the site being loaded (and placed a card's shape, or stood the game camera's party). Driven through
    QApplication.sendEvent, the click picks on the map before the reload (anti-vacuity), picks nothing while it reads,
    and picks again once it lands."""
    panel, view, _first, got = _drawn_panel(monkeypatch)
    _click(view)
    assert len(got) == 1 and got[0] is not None and got[0][1] == "Terrain"
    marker = view.marker
    monkeypatch.setattr(V, "load_scene", lambda site, **_k: (V.pack([GROUND]), {}))
    _hold_threads(monkeypatch)
    panel.load(R.RenderSite(cells=((0, 0),), game=None))
    assert view.picks_held
    view.marker = None
    _click(view)
    assert len(got) == 1, "a click during the reload picked"
    assert view.marker is None                                        # no pin either
    _mouse(view, "press", (160, 120))                                 # a drag still orbits: the map is alive
    yaw = view.camera.yaw
    _mouse(view, "move", (220, 120))
    _mouse(view, "release", (220, 120))
    assert view.camera.yaw != yaw and len(got) == 1
    _Held.started.pop(0)()                                            # it lands
    assert not view.picks_held
    view.camera = V.OrbitCamera(target=(30.0, 0.0, -30.0), yaw=10.0, pitch=40.0, dist=80.0)
    _click(view)
    assert len(got) == 2 and got[1] is not None and view.marker == got[1][0]
    assert marker is not None


def test_a_reload_that_fails_lets_the_held_clicks_go_with_its_message(app, monkeypatch):
    panel, view, _first, _got = _drawn_panel(monkeypatch)

    def boom(site, **_k):
        raise OSError("a block could not be read")
    monkeypatch.setattr(V, "load_scene", boom)
    panel.load(R.RenderSite(cells=((0, 0),), game=None), sync=True)
    assert panel._stack.currentWidget() is panel._status and "could not be read" in panel.status_text()
    assert not panel.reloading() and panel.reload_chip.isHidden() and not view.picks_held


def test_the_world_tab_s_reload_goes_through_the_held_lane(app, tmp_path, monkeypatch):
    """THE CALL SITE: the World tab's own reload (an Accept, an Undo, a draw switch) is the panel's load, so the map
    it shows stays up through it."""
    game = _fake_game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    monkeypatch.setattr(V, "gl_available", lambda: True)
    monkeypatch.setattr(V, "load_scene", lambda site, **_k: (V.pack([GROUND]), {}))
    doc.set_view_mode("3d", sync=True)
    panel = doc._view3d
    assert panel.drawn()
    first = panel.view.packed
    _hold_threads(monkeypatch)
    doc._load_view3d()                                                # what an Accept or a draw switch does
    assert panel.drawn() and panel.view.packed is first and panel.reloading() and panel.view.picks_held
    _Held.started.pop(0)()
    assert not panel.reloading() and panel.view.packed is not first


def test_the_reload_chip_carries_no_tooltip_the_mouse_cannot_reach(app, monkeypatch):
    """The chip is transparent to the mouse (a drag over it still orbits), so Qt hands the hover to the view under
    it and never asks the chip for a tooltip: its "Orbit, pan and zoom still work" could never be seen (review of
    the lane). No widget of the panel that the mouse passes through may carry one; the chip's teaching is its
    accessible description, which a screen reader reaches whatever the mouse does."""
    from PySide6.QtWidgets import QWidget
    panel, view, _first, _got = _drawn_panel(monkeypatch)
    monkeypatch.setattr(V, "load_scene", lambda site, **_k: (V.pack([GROUND]), {}))
    _hold_threads(monkeypatch)
    panel.load(R.RenderSite(cells=((0, 0),), game=None))
    chip = panel.reload_chip
    assert not chip.isHidden() and chip.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    # Qt's own choice of the widget under the cursor (mouse and tooltip both), at a point on the chip's words: the
    # view, never the chip (near its left end: offscreen text widths are fiction, and the chip may outrun the view)
    on_chip = chip.geometry().topLeft() + QPoint(4, chip.height() // 2)
    assert chip.geometry().contains(on_chip) and view.geometry().contains(on_chip)
    assert panel._host.childAt(on_chip) is view
    deaf = [type(w).__name__ for w in [panel, *panel.findChildren(QWidget)]
            if w.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) and w.toolTip()]
    assert deaf == [], f"a tooltip nobody can hover: {deaf}"
    assert "Orbit, pan and zoom still work" in chip.accessibleDescription()
    assert chip.accessibleName().endswith(V.RELOAD_CHIP_TEXT)          # (the chip's words, named as they are drawn)


def test_holding_the_panel_s_worker_holds_no_other_thread(app, monkeypatch):
    """The fences hold the panel's worker by swapping the module's own ``threading`` name: a thread anything else
    starts meanwhile still runs (the process-wide patch they used held every one), and the panel's is held."""
    _hold_threads(monkeypatch)
    ran = threading.Event()
    other = threading.Thread(target=ran.set, name="elsewhere", daemon=True)
    other.start()
    other.join(5)
    assert ran.is_set(), "a thread started outside the panel was held"
    monkeypatch.setattr(V, "gl_available", lambda: True)
    panel = V.WorldView3DPanel(PAL)
    panel.load(R.RenderSite(cells=((0, 0),), game=None))
    assert len(_Held.started) == 1                                     # the panel's own worker: held


# ---------------------------------------------------------------- V2: naming a landmass without a double-click
@pytest.mark.parametrize("key", [Qt.Key.Key_F2, Qt.Key.Key_Return, Qt.Key.Key_Enter], ids=["F2", "Return", "Enter"])
def test_f2_or_return_on_the_selected_block_names_its_landmass(app, tmp_path, key):
    """The double-click was the only door (GUI audit :217). Delivered through Qt, the rename key on the atlas asks
    for the selected deployed block's name and writes it; on a block with no file of the folder's it asks nothing."""
    game = _fake_game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    asked = []
    doc._ask_name = lambda current: asked.append(current) or ("The Bench", True)    # the modal seam
    doc.canvas.select((14, 19))                                       # open ocean: nothing of the folder's
    _key(doc.canvas, key)
    assert asked == []
    doc.canvas.select((3, 17))
    _key(doc.canvas, key)
    assert asked == [""] and doc._census.name_for((3, 17)) == "The Bench"
    assert "The Bench" in doc.sel_title.text()
    assert [it for it in doc.canvas.scene().items() if it.data(0) == "plate"]


def test_the_name_landmass_button_names_the_selected_block_and_says_why_not(app, tmp_path):
    game = _fake_game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    btn = doc.name_btn
    assert btn.text() == "Name landmass…" and not btn.isHidden()
    assert not btn.isEnabled() and "Select one of your blocks" in btn.toolTip()
    doc.canvas.select((14, 19))                                       # open ocean: no file of the folder's
    assert not btn.isEnabled() and not btn.isHidden() and "Only a block this folder deploys" in btn.toolTip()
    doc.canvas.select((4, 17))
    assert btn.isEnabled() and "atlas-names.json" in btn.toolTip() and "F2" in btn.toolTip()
    asked = []
    doc._ask_name = lambda current: asked.append(current) or ("Twin Isles", True)
    btn.click()
    assert asked == [""] and doc._census.name_for((3, 17)) == "Twin Isles"   # the whole landmass: (3,17) is in it
    assert btn.isEnabled()                                            # still on the named block


def test_the_name_button_is_the_chart_s_and_the_3d_page_puts_it_away(app, tmp_path, monkeypatch):
    """On the 3D page the strip's fact lines are a picked point's (long), and the button beside them wrapped them a
    line deeper at 150%, taking the view's height; the nameplates it sets are drawn on the chart. It goes with the
    chart, and comes back with it."""
    game = _fake_game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    assert not doc.name_btn.isHidden()
    monkeypatch.setattr(V, "gl_available", lambda: True)
    monkeypatch.setattr(V, "load_scene", lambda site, **_k: (V.pack([GROUND]), {}))
    doc.set_view_mode("3d", sync=True)
    assert doc.name_btn.isHidden()
    doc.view3d_btn.click()                                            # back to the chart, the real click
    assert not doc.name_btn.isHidden()


# ---------------------------------------------------------------- V3: the landmark card's field list follows the facts
def test_the_landmark_s_field_list_is_read_again_on_each_open_keeping_what_was_typed(app, tmp_path):
    """The Enters list was filled once (``if count(): return``), so a field a deploy registered after the first open
    never appeared, and a world switch kept the old world's list (GUI audit :218). Each open reads the facts again and
    each read rebuilds the list; the typed id stays as typed."""
    from .test_worldlandmark import _Card, _plan
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    items = lambda: [tool.enters_box.itemText(k) for k in range(tool.enters_box.count())]   # noqa: E731
    assert items() == ["4010  (FF9CustomMap)", "6500  (FF9CustomMap)"] and c.reads == 1
    tool.enters_box.setEditText("31999")
    tool.close_tool()
    real = tool._outline_fn

    def deployed(key):                                                # a deploy registered 7000 meanwhile
        f = real(key)
        f["fields"] = {**f["fields"], 7000: "FF9CustomMap"}
        return f
    tool._outline_fn = deployed
    tool.open_tool()
    assert c.reads == 2, "the open used the first read's facts"
    assert items() == ["4010  (FF9CustomMap)", "6500  (FF9CustomMap)", "7000  (FF9CustomMap)"]
    assert tool.enters_box.currentText() == "31999" and tool.enters() == 31999
    tool.close_tool()
    tool._outline_fn = lambda key: {"fields": {9100: "FF9CustomMap-world"}, "placed": []}   # another world's fields
    tool.world_changed()
    tool.open_tool()
    assert items() == ["9100  (FF9CustomMap-world)"]
    assert tool.enters_box.currentText() == "31999"


def test_a_facts_read_while_the_card_is_open_rebuilds_the_list_too(app, tmp_path):
    from .test_worldlandmark import _Card, _plan
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    tool.enters_box.setCurrentIndex(1)
    assert tool.enters() == 6500
    tool._outline_fn = lambda key: {"fields": {6500: "FF9CustomMap", 6600: "FF9CustomMap"}, "placed": []}
    tool._outlines = {}
    tool._load_outline(tool.donor())                                  # what a Place or Remove does after it lands
    assert [tool.enters_box.itemText(k) for k in range(tool.enters_box.count())] == ["6500  (FF9CustomMap)",
                                                                                      "6600  (FF9CustomMap)"]
    assert tool.enters() == 6500                                      # the pick kept, as its words


def _items(box):
    return [box.itemText(k) for k in range(box.count())]


@pytest.mark.parametrize("start", ["6500", "31999"], ids=["a-listed-id", "a-typed-id"])
def test_typing_inside_an_id_types_where_the_caret_is(app, tmp_path, start):
    """Every keystroke in the Enters box replays the cached facts (editTextChanged -> _handles_changed ->
    _load_outline), and each replay cleared and refilled the list and set the text back: the caret jumped to the end
    and the box's undo was wiped, so a digit typed inside an id landed at its end (review of the lane: 6500, caret
    after the 6, typed 1 -> 61500 with the caret at 5). Keys delivered through Qt: they land where the caret is, the
    caret follows them, Ctrl+Z still has the typing to undo, and the facts were read once."""
    from PySide6.QtTest import QTest
    from .test_worldlandmark import _Card, _plan
    c = _Card(app, tmp_path, _plan)
    box = c.tool.enters_box
    edit = box.lineEdit()
    assert _items(box) == ["4010  (FF9CustomMap)", "6500  (FF9CustomMap)"]   # (anti-vacuity: a list to rebuild)
    box.setEditText(start)
    edit.setCursorPosition(1)
    QTest.keyClick(edit, Qt.Key.Key_2)
    QTest.keyClick(edit, Qt.Key.Key_4)
    want = start[0] + "24" + start[1:]
    assert box.currentText() == want and edit.cursorPosition() == 3, (box.currentText(), edit.cursorPosition())
    assert edit.isUndoAvailable(), "the typing cannot be undone"
    assert c.tool.enters() == int(want) and c.reads == 1
    assert _items(box) == ["4010  (FF9CustomMap)", "6500  (FF9CustomMap)"]


def test_a_read_that_changes_the_list_keeps_the_caret_and_the_selection(app, tmp_path):
    """A rebuild that is owed (the facts' fields moved) sets the text back, which put the caret at the end: the caret,
    or the selection with its caret on the same end, stays where the author had it."""
    from .test_worldlandmark import _Card, _plan
    c = _Card(app, tmp_path, _plan)
    tool = c.tool
    box, edit = tool.enters_box, tool.enters_box.lineEdit()
    reads = iter([{6500: "FF9CustomMap", 7000: "FF9CustomMap"}, {7000: "FF9CustomMap"},
                  {7000: "FF9CustomMap", 7100: "FF9CustomMap"}])

    def read_again():
        fields = next(reads)
        tool._outline_fn = lambda key: {"fields": dict(fields), "placed": []}
        tool._outlines = {}
        tool._load_outline(tool.donor())                              # what a Place or Remove does after it lands
        return [int(t.split()[0]) for t in _items(box)]

    box.setEditText("31999")
    edit.setCursorPosition(2)
    assert read_again() == [6500, 7000]                               # (anti-vacuity: the list was rebuilt)
    assert box.currentText() == "31999" and edit.cursorPosition() == 2 and not edit.hasSelectedText()
    edit.setSelection(4, -3)                                          # "199" selected, the caret at its start
    assert read_again() == [7000]
    assert (edit.selectedText(), edit.selectionStart(), edit.cursorPosition()) == ("199", 1, 1)
    edit.setSelection(1, 3)                                           # ...and with the caret at its end
    assert read_again() == [7000, 7100]
    assert (edit.selectedText(), edit.selectionStart(), edit.cursorPosition()) == ("199", 1, 4)
    assert box.currentText() == "31999" and tool.enters() == 31999


# ---------------------------------------------------------------- V4: the GL objects go with their context current
class _Ctx(QObject):
    aboutToBeDestroyed = Signal()


class _Scene:
    """Stands in for _GLScene (no GL offscreen): records init and release and whether a context was current."""

    def __init__(self, log):
        self.log = log

    def init(self):
        self.log.append("init")

    def release(self):
        self.log.append("release")


def _gl_view(log):
    """The real view class with only its context and GL scene stood in (instance seams, never a Qt class patch)."""
    view = V.WorldView3D()
    ctx = _Ctx()
    view._scene = _Scene(log)
    view.context = lambda: ctx
    view.makeCurrent = lambda: log.append("current")
    view.doneCurrent = lambda: log.append("done")
    return view, ctx


def _quit_receivers(app):
    from PySide6.QtCore import SIGNAL
    return app.receivers(SIGNAL("aboutToQuit()"))


def test_the_view_frees_its_gl_objects_when_its_context_goes(app):
    """release_gl had no caller: the buffers, textures and shader were destroyed with no context current (GUI audit
    :165). initializeGL hands it the context's aboutToBeDestroyed and the application's aboutToQuit (any quit, the
    Workspace's close or the upgrade's bare quit), and it frees them inside a current context, once. (Natively, the
    quit path was measured freeing a real scene with its context current; the widget's own destruction reaches no
    Python slot, which is why the World tab's shutdown releases first -- fenced below.)"""
    log = []
    view, ctx = _gl_view(log)
    quits = _quit_receivers(app)
    view.initializeGL()
    assert view._ready and log == ["init"]
    assert _quit_receivers(app) == quits + 1, "release_gl is not on the application's quit"
    view.initializeGL()                                                # a second context: one quit hook, still
    assert _quit_receivers(app) == quits + 1
    log.clear()
    log.append("init")
    ctx.aboutToBeDestroyed.emit()
    assert log == ["init", "current", "release", "done"]
    ctx.aboutToBeDestroyed.emit()                                      # once: a second call frees nothing twice
    view.release_gl()
    assert log == ["init", "current", "release", "done"] and not view._ready


def test_a_failed_init_hooks_nothing(app):
    log = []
    view, ctx = _gl_view(log)

    def broken():
        raise V.GLUnavailable("no shader")
    view._scene.init = broken
    said = []
    view.gl_failed.connect(said.append)
    view.initializeGL()
    ctx.aboutToBeDestroyed.emit()
    assert said == ["no shader"] and log == []


def test_the_world_tab_s_shutdown_frees_the_view_s_gl_objects_however_its_jobs_end(app, tmp_path, monkeypatch):
    """THE CALL SITE: the Workspace's close runs WorldDoc.shutdown while every window still stands; it ends with the
    view freeing its GL objects, also when a job it waited for never ended (the loop's early way out)."""
    game = _fake_game(tmp_path)
    for never_ends in (False, True):
        doc = _doc(game, tmp_path)
        doc.refresh(sync=True)
        monkeypatch.setattr(V, "gl_available", lambda: True)
        monkeypatch.setattr(V, "load_scene", lambda site, **_k: (V.pack([GROUND]), {}))
        doc.set_view_mode("3d", sync=True)
        log = []
        view = doc._view3d.view
        view._scene, view._ready = _Scene(log), True
        ctx = _Ctx()
        view.context = lambda: ctx
        view.makeCurrent = lambda: log.append("current")
        view.doneCurrent = lambda: log.append("done")
        if never_ends:
            class Stuck:
                def wait(self):
                    return False
            monkeypatch.setattr(doc._recipe, "closing_runner", lambda: Stuck())
        doc.shutdown()
        assert log == ["current", "release", "done"], (never_ends, log)


def _shut_doc(tmp_path, monkeypatch):
    """A World tab on its 3D page, its view's context and GL scene stood in (the log records the release)."""
    doc = _doc(_fake_game(tmp_path), tmp_path)
    doc.refresh(sync=True)
    monkeypatch.setattr(V, "gl_available", lambda: True)
    monkeypatch.setattr(V, "load_scene", lambda site, **_k: (V.pack([GROUND]), {}))
    doc.set_view_mode("3d", sync=True)
    log = []
    view = doc._view3d.view
    view._scene, view._ready = _Scene(log), True
    ctx = _Ctx()
    view.context = lambda: ctx
    view.makeCurrent = lambda: log.append("current")
    view.doneCurrent = lambda: log.append("done")
    return doc, log


@pytest.mark.parametrize("where", ["wait", "close_in_game_edit"])
def test_the_world_tab_s_shutdown_frees_the_gl_objects_when_its_job_loop_raises(app, tmp_path, monkeypatch, where):
    """The release is the shutdown's last word however the job loop ends, a raise included: a job's wait or the
    in-game edit's close raising still frees the view's GL objects with their context current, and the error still
    goes up to the Workspace's close (it is not swallowed). The loop's two normal ends cannot tell a try/finally from
    plain sequence; this one can (review of the lane)."""
    doc, log = _shut_doc(tmp_path, monkeypatch)

    def boom():
        raise RuntimeError("the job's process could not be waited for")
    if where == "wait":
        monkeypatch.setattr(doc._recipe, "closing_runner", lambda: SimpleNamespace(wait=boom))
    else:
        monkeypatch.setattr(doc._recipe, "close_in_game_edit", boom)
    with pytest.raises(RuntimeError, match="could not be waited for"):
        doc.shutdown()
    assert log == ["current", "release", "done"], log


class _Chain:
    """A runner whose every job's done starts the next, ``n`` jobs in all: a Delete's or an Edit's put-back on the
    recipe bar's StepWorker (R1 made each replay its own job, a step composed again three)."""

    def __init__(self, n):
        self.left = n

    def busy(self):
        return self.left > 0

    def wait(self, msecs=-1):
        self.left -= 1                                                # this job's done ran, and started the next
        return True


def test_the_world_tab_s_shutdown_waits_a_put_back_of_any_length(app, tmp_path, monkeypatch):
    """The close waited one job per pass, 256 passes at most: with each put-back replay its own worker job, a Delete
    with ~300 steps after the picked one closed with 45 replays still queued, the edit open and a replay cut by the
    exit (measured on a 301-step draft: review of the merged batch 7). The loop runs while jobs end."""
    doc, log = _shut_doc(tmp_path, monkeypatch)
    chain = _Chain(300)
    monkeypatch.setattr(doc._recipe, "closing_runner", lambda: chain if chain.busy() else None)
    doc.shutdown()
    assert chain.left == 0, f"the close returned with {chain.left} jobs still to run"
    assert log == ["current", "release", "done"], log


def test_the_world_tab_s_shutdown_ends_when_a_close_starts_nothing(app, tmp_path, monkeypatch):
    """Its other bound: an in-game edit's close that says it started something, yet nothing runs, is not asked
    forever (the pass count bounded that before)."""
    doc, log = _shut_doc(tmp_path, monkeypatch)
    asked = []
    monkeypatch.setattr(doc._recipe, "close_in_game_edit", lambda: asked.append(1) or True)
    doc.shutdown()
    assert 1 <= len(asked) <= 8 and log == ["current", "release", "done"], (len(asked), log)


def test_on_a_real_context_the_view_frees_its_scene(app):
    """The real GL path, end to end: a shown view, a scene uploaded, then release_gl empties it."""
    if not V.gl_available():
        pytest.skip("no OpenGL context on this platform (offscreen): the real-context release runs only natively; "
                    "offscreen the seams above hold it")
    view = V.WorldView3D()
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    view.resize(160, 120)
    view.set_scene(V.pack([GROUND]), {})
    view.show()
    t = time.time()
    while not view._scene.vbos and time.time() - t < 10:
        view.repaint()
        app.processEvents()
    assert view._scene.vbos and view._scene.prog is not None
    view.release_gl()
    assert view._scene.vbos == {} and view._scene.prog is None and not view._ready
    view.close()


# ---------------------------------------------------------------- V5: the scan's folder reads, off the window's thread
def test_a_refused_dictionary_patch_read_lands_in_the_error_guide(app, tmp_path, monkeypatch):
    """ACL-deny a loaded DictionaryPatch: the blank-world status read in world_entries raised out of refresh(), on the
    window's thread, with nothing said (GUI audit :163). It lands in the error guide, as any failed scan does."""
    from ff9mapkit.world import blankworld as BW
    game = _fake_game(tmp_path)

    def denied(g, folder):
        raise PermissionError(13, "Access is denied", str(Path(g) / folder / "DictionaryPatch.txt"))
    doc = _doc(game, tmp_path)
    with monkeypatch.context() as mp:
        mp.setattr(BW, "status", denied)
        doc.refresh(sync=True)                                        # (it raised here)
    assert doc._guide_state[0] == "error" and doc._stack.currentWidget() is doc._guide_page
    assert "Access is denied" in doc._guide_state[1] and "DictionaryPatch.txt" in doc._guide_state[1]
    assert not doc._busy and doc.rescan_btn.isEnabled() and doc.rescan_btn.text() == "Rescan"
    doc.refresh(sync=True)                                            # the read allowed again: Rescan paints
    assert doc._stack.currentWidget() is doc._atlas_page and doc._census.root == game / "FF9CustomMap-world"


def _land(app, doc, timeout=20.0):
    t = time.time()
    while doc._busy:
        assert time.time() - t < timeout, "the scan never landed"
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()


def test_the_folder_list_is_read_on_the_scan_s_worker(app, tmp_path, monkeypatch):
    """find_world_trees and world_entries (each blank-world status reads every folder's DictionaryPatch) ran on the
    window's thread before the worker started. Every read is on the worker now, and the landing fills the box."""
    game = _fake_game(tmp_path)
    where = []
    for name in ("find_world_trees", "world_entries", "scan_tree"):
        real = getattr(worldscan, name)
        monkeypatch.setattr(worldscan, name, lambda *a, _r=real, _n=name, **k: (
            where.append((_n, threading.current_thread() is threading.main_thread())), _r(*a, **k))[1])
    doc = _doc(game, tmp_path)
    doc.refresh()
    assert doc._busy
    _land(app, doc)
    assert [n for n, _main in where] == ["find_world_trees", "world_entries", "scan_tree"]
    assert not any(main for _n, main in where), where
    assert doc._stack.currentWidget() is doc._atlas_page and doc.folder_box.count() >= 1
    assert doc.folder_box.currentData() == (game / "FF9CustomMap-world", 1)


def test_a_refused_read_on_the_worker_lands_in_the_error_guide_too(app, tmp_path, monkeypatch):
    from ff9mapkit.world import blankworld as BW
    game = _fake_game(tmp_path)
    monkeypatch.setattr(BW, "status", lambda g, folder: (_ for _ in ()).throw(PermissionError(13, "Access is denied")))
    doc = _doc(game, tmp_path)
    doc.refresh()
    _land(app, doc)
    assert doc._guide_state[0] == "error" and "Access is denied" in doc._guide_state[1]


def test_a_blank_world_s_summary_reads_its_status_on_the_worker(app, tmp_path, monkeypatch):
    """The blank world's summary words (its id, whether the game loads it) were one more status read in _paint, on
    the window's thread: the scan's worker reads it with the rest, and the summary says it."""
    from ff9mapkit.world import blankworld as BW
    game = _fake_game(tmp_path)
    w = game / "FF9CustomMap-world"
    calls = []
    real = BW.status

    def status(g, folder):
        calls.append(threading.current_thread() is threading.main_thread())
        st = real(g, folder)
        return {**st, "registered": True, "id": 9013, "loaded": True}
    monkeypatch.setattr(BW, "status", status)
    doc = _doc(game, tmp_path)
    doc.refresh()
    _land(app, doc)
    doc.refresh(folder=(w, BW.SENTINEL_DISC))
    _land(app, doc)
    assert doc._census.disc == BW.SENTINEL_DISC and "Blank world 9013" in doc.summary_lbl.text()
    assert calls and not any(calls), calls


def _blank_world_status(monkeypatch, *, summary_fails):
    """BW.status as world_entries sees it (a registered blank world 9013 in FF9CustomMap-world), and as the scan's own
    summary read sees it: the same, or refused (``summary_fails``). Records each read's thread (True: the window's)."""
    from ff9mapkit.world import blankworld as BW
    real_status, real_entries = BW.status, worldscan.world_entries
    listing = threading.local()
    where = []

    def entries(game, trees):
        listing.on = True
        try:
            return real_entries(game, trees)
        finally:
            listing.on = False

    def status(g, folder):
        where.append(threading.current_thread() is threading.main_thread())
        if summary_fails and not getattr(listing, "on", False):
            raise PermissionError(13, "Access is denied", str(Path(g) / folder / "DictionaryPatch.txt"))
        return {**real_status(g, folder), "registered": True, "id": 9013, "loaded": True}
    monkeypatch.setattr(worldscan, "world_entries", entries)
    monkeypatch.setattr(BW, "status", status)
    return where


def _on_blank_world(app, doc, game):
    from ff9mapkit.world import blankworld as BW
    doc.refresh()
    _land(app, doc)
    doc.refresh(folder=(game / "FF9CustomMap-world", BW.SENTINEL_DISC))
    _land(app, doc)
    assert doc._census.disc == BW.SENTINEL_DISC                       # (anti-vacuity: the blank world is shown)


def test_a_summary_read_that_failed_on_the_worker_is_not_read_again_on_the_window_s_thread(app, tmp_path,
                                                                                          monkeypatch):
    """The scan's worker reads the blank world's status for the summary; where that read failed, _blank_words read it
    AGAIN in _paint, on the window's thread -- exactly the slow or refused share the read was moved off it for
    (review of the lane). The summary falls back to its plain words, and nothing is read on the window's thread."""
    game = _fake_game(tmp_path)
    where = _blank_world_status(monkeypatch, summary_fails=True)
    doc = _doc(game, tmp_path)
    _on_blank_world(app, doc, game)
    assert doc.summary_lbl.text().startswith("Blank world: open sea"), doc.summary_lbl.text()
    assert where and not any(where), f"a status read on the window's thread: {where}"


class _ShowCard:
    """The open carry card Show in game was clicked on (an instance seam): what it was told."""

    def __init__(self):
        self.said = []

    def isHidden(self):                                               # noqa: N802 (the Qt name the doc asks)
        return False

    def _say(self, text, state):
        self.said.append((text, state))


@pytest.mark.parametrize("summary_fails", [False, True], ids=["read", "refused"])
def test_show_in_game_on_a_blank_world_reads_no_status_on_the_window_s_thread(app, tmp_path, monkeypatch,
                                                                             summary_fails):
    """A carry card's Show in game (WorldDoc._card_reload) read the blank world's status on the window's thread, with
    no guard: a refused DictionaryPatch raised out of the click (review of the lane). It names the world from the
    read the scan made on its worker; where that read was refused, the card says why and nothing is sent to the game
    (a reload without its world could put the party in another one)."""
    game = _fake_game(tmp_path)
    where = _blank_world_status(monkeypatch, summary_fails=summary_fails)
    sent = []
    doc = _doc(game, tmp_path, on_reload=lambda x, z, **kw: sent.append((x, z, kw)))
    _on_blank_world(app, doc, game)
    card = _ShowCard()
    monkeypatch.setattr(doc, "_carry_tools", lambda: [card])
    doc._card_reload(1.0, 2.0)                                        # (it raised here, refused)
    assert where and not any(where), f"a status read on the window's thread: {where}"
    if summary_fails:
        assert sent == []
        ((text, state),) = card.said
        assert state == "error" and "Not shown in game" in text and "Access is denied" in text and "Rescan" in text
    else:
        assert sent == [(1.0, 2.0, {"world": 9013})] and card.said == []


class _HeldJob:
    """A card's runner holding its job until :meth:`wait`, whose done may start the next job, as a real one's does."""

    def __init__(self):
        self.held = None

    def start(self, argv, cwd, done):
        self.held = (argv, done)

    def busy(self):
        return self.held is not None

    def wait(self, msecs=-1):
        from ff9mapkit import cli
        argv, done = self.held
        self.held = None
        done(cli.main([str(a) for a in argv[3:]]), "")
        return True

    def kill(self):
        self.held = None


@pytest.mark.parametrize("blank_draft", [False, True], ids=["no-blank-draft", "blank-draft"])
def test_a_world_switch_landing_during_an_accept_records_it_in_the_draft_it_wrote(app, tmp_path, monkeypatch,
                                                                                  blank_draft):
    """V5 moved the shown world when a scan LANDS (_take_listing), and _finish took the listing before _paint waited
    for a writing card: an Accept clicked while the folder box's pick of the same folder's blank world was being read
    wrote FF9CustomMap-world.draft and sought its history step in the blank world's draft. The step stayed pending
    in the one, and the card said Python's NoneType words (no blank draft yet) or, falsely, that the write was taken
    back (review of the merged batch 7). A landing scan waits for the cards' writes before the world moves."""
    from ff9mapkit.world import blankworld as BW
    from ff9mapkit.world import draft as D
    from ff9mapkit.world import mesh as M
    from .test_world_interior import _mains_grid
    from .test_worldrecipe import _doc as _recipe_doc
    from .test_worldrecipe import _two_islands
    game = _two_islands(monkeypatch, tmp_path)
    land = _mains_grid()                                              # land in the folder's blank world: the box
    land.name, land.x, land.y = "Block[3][3] Terrain", 3, 3           # offers it
    M.deploy_override(land, mod_folder="FF9CustomMap-world", game=game, part="Terrain", disc=BW.SENTINEL_DISC)
    drafts = tmp_path / "drafts"
    d9 = (D.ensure_draft(game / "FF9CustomMap-world", game=game, root=drafts, disc=BW.SENTINEL_DISC)
          if blank_draft else None)                                   # (the author edited the blank world before)
    doc, _run = _recipe_doc(app, game, tmp_path, tmp_path / "saved.toml")
    doc.set_view_mode("3d", sync=True)
    forest = doc.open_forest(sync=True)
    forest.donor_box.setCurrentIndex(forest.donor_box.findData("15,15"))
    forest._runner = held = _HeldJob()
    forest.place(26.0, -26.0, 3.2)
    forest._timer.stop()
    forest._check()
    held.wait()                                                       # the check
    _hold_threads(monkeypatch, module=WD)                             # the scan's worker reads when the test says
    doc.refresh(folder=(game / "FF9CustomMap-world", BW.SENTINEL_DISC))   # the folder box picks the blank world
    assert doc._busy and doc._disc == 1 and len(_Held.started) == 1
    assert forest.accept_btn.isEnabled(), forest.verdict_lbl.text()   # (its verdict stands while the scan reads)
    forest.accept_btn.click()
    assert held.busy() and forest.writing()
    _Held.started.pop(0)()                                            # the scan lands, as its worker lands it
    assert doc._census.disc == BW.SENTINEL_DISC and doc._disc == BW.SENTINEL_DISC and not held.busy()
    draft = drafts / "FF9CustomMap-world.draft"
    h = D.history(draft)
    assert h["cursor"] == 1 and len(h["steps"]) == 1, (h["cursor"], h["steps"], forest.verdict_lbl.text())
    assert not (draft / D.HISTORY_DIR / D._PENDING).exists()          # the write and its record, in one draft
    if d9 is not None:
        assert D.history(d9)["cursor"] == 0 and not (d9 / D.HISTORY_DIR / D._PENDING).exists()
    else:
        assert not D.is_draft(D.draft_path(game / "FF9CustomMap-world", root=drafts, disc=BW.SENTINEL_DISC))
    said = " ".join(w.text() for w in forest.findChildren(type(forest.verdict_lbl)))
    assert "Not written" not in said and "NoneType" not in said, said


# ---------------------------------------------------------------- V6: the QProcess runner leaves the shipped package
# a joined line's join: a keyword, a gap, code (``else                 "Relaunch``) or code, a gap, a keyword
# (``NotRunning                 and``). Measured: it finds both audit-base lines and nothing on this branch.
RUN_ON = re.compile(r"\b(and|or|else|if|not|in)\b {8,}\S|[^\s#] {8,}(and|or|else|if)\b")


def _code_lines(path):
    """Each line's code: a whole-line comment is none, an inline one (after two spaces) is cut off."""
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        cut = line.find("  #")
        yield n, line if cut < 0 else line[:cut]


def test_the_shipped_package_carries_no_qprocess_runner(app):
    """QProcessRunner had no production caller (the cards and the recipe bar run JobRunner); only tests and the
    overworld-editor labs used it (GUI audit :166). It is a test and lab helper now."""
    from ff9mapkit.workspace import worldforest as WF
    from ._qprocess_runner import QProcessRunner
    assert not hasattr(WF, "QProcessRunner")
    pkg = KIT / "ff9mapkit"
    named = [str(p.relative_to(pkg)) for p in pkg.rglob("*.py") if "QProcessRunner" in p.read_text(encoding="utf-8")]
    assert named == [], named
    assert {"start", "kill", "busy", "wait"} <= set(dir(QProcessRunner))     # the runner contract, kept


def test_every_importer_of_the_runner_takes_it_from_the_helper():
    studies = REPO / "studies" / "overworld-editor"
    if not studies.is_dir():
        pytest.skip("the overworld-editor labs are not in this checkout")
    files = [p for p in list(studies.glob("*.py")) + list((studies / "perf").glob("*.py"))
             if "QProcessRunner" in p.read_text(encoding="utf-8")]
    assert files                                                      # (anti-vacuity: the labs do use it)
    stale = [p.name for p in files
             if re.search(r"worldforest import[^\n]*QProcessRunner|WF\.QProcessRunner", p.read_text(encoding="utf-8"))]
    assert stale == [], stale
    tests = [p.name for p in (KIT / "tests").glob("test_*.py") if p.name != Path(__file__).name   # (this fence's own
             and re.search(r"worldforest import[^\n]*QProcessRunner", p.read_text(encoding="utf-8"))]   # pattern)
    assert tests == [], tests


@pytest.mark.parametrize("rel", ["ff9mapkit/workspace/worldforest.py", "ff9mapkit/workspace/worldlandmark.py",
                                 "tests/_qprocess_runner.py"])
def test_no_run_on_lines_where_the_audit_found_them(rel):
    """Two statements' worth of code joined by a run of spaces (``...NotRunning                 and ...``,
    ``... else                 "Relaunch..."``): the remains of a lost line break, at worldforest :117 and
    worldlandmark :299."""
    path = KIT / rel
    hits = [(n, line.strip()[:80]) for n, line in _code_lines(path) if RUN_ON.search(line)]
    assert hits == [], hits

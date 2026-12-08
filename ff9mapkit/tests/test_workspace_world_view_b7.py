"""World-tab GUI fixes, batch 7 (``workspace/worldview3d.py``, ``worlddoc.py``, ``worldlandmark.py``,
``worldforest.py``): a reload keeps the 3D map up behind a chip and holds its clicks, a landmass is named from the
keyboard and from a button, the landmark card's field list follows every facts read, the view's GL objects are freed
with their context current, the scan's folder reads leave the window's thread and a refused one lands in the error
guide, and the QProcess runner leaves the shipped package for a test and lab helper.

Hermetic: every install is a tmp tree (``_no_real_install`` closes the real-install fall-through), every WorldDoc pins
its game path and its drafts root, the stock grid is a seam returning nothing, workers are held or waited on. No GL
context offscreen: the 3D fences drive the real view class through Qt's event delivery and stand stubs in only for
the context and the GL scene; the one that needs a real context skips with its reason here."""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6", reason="GUI extra not installed")
np = pytest.importorskip("numpy")

from PySide6.QtCore import QEvent, QObject, Qt, Signal                  # noqa: E402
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
    """threading.Thread, held: the worker runs only when the test says its read lands."""
    started = None

    def __init__(self, target, args=(), daemon=None):
        self.go = lambda: target(*args)

    def start(self):
        _Held.started.append(self.go)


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
    _Held.started = []
    monkeypatch.setattr(V.threading, "Thread", _Held)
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
    _Held.started = []
    monkeypatch.setattr(V.threading, "Thread", _Held)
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
    _Held.started = []
    monkeypatch.setattr(V.threading, "Thread", _Held)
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
    _Held.started = []
    monkeypatch.setattr(V.threading, "Thread", _Held)
    doc._load_view3d()                                                # what an Accept or a draw switch does
    assert panel.drawn() and panel.view.packed is first and panel.reloading() and panel.view.picks_held
    _Held.started.pop(0)()
    assert not panel.reloading() and panel.view.packed is not first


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

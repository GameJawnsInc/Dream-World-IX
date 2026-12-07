"""Fences for the World tab's async seams (:mod:`ff9mapkit.workspace.worlddoc`, :mod:`ff9mapkit.workspace.worldview3d`):
a folder picked while a scan runs, the 3D page after a chart-mode switch, the camera across a reload, a declined or
doubled blank-world start, and the Copy button's restore timer.

Every game path is a pinned tmp tree (the doc's ``game_path_fn`` seam), drafts go under tmp_path, and no GL view is
ever built: offscreen has no OpenGL, so the panel's reader (``_work``) or its view class is stubbed and the decision
-- what loads, what focuses -- is what is judged.
"""

from __future__ import annotations

import os
import struct

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtCore import Signal                                               # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget                              # noqa: E402

from ff9mapkit.editor.theme import pick_palette                                  # noqa: E402
from ff9mapkit.workspace import worlddoc as WD                                   # noqa: E402
from ff9mapkit.workspace import worldview3d as V                                 # noqa: E402

A_NAME, B_NAME = "FF9CustomMap-world", "FF9CustomMap-lab"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolate_data_dir(tmp_path, monkeypatch):
    """The scan's stock-context cache lives under provision.cache_dir(): pinned per test (never the real cache)."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "data"))


def _mesh_bytes(vcount=12, icount=12):
    out = bytearray(b"F9WM")
    out += struct.pack("<iiii", 1, vcount, icount, 0)
    for i in range(vcount):
        out += struct.pack("<3f", float(i), 0.0, float(i))
    out += struct.pack("<%di" % icount, *([0] * icount))
    return bytes(out)


def _put(mod, bx, by, name, data):
    d = mod / "FF9_Data" / "WorldMap" / "Disc1" / "0_1" / f"r{by}"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"Block[{bx}][{by}] {name}").write_bytes(data)


def _game(tmp_path):
    """A pinned install with two world folders, each with one land block of its own."""
    game = tmp_path / "game"
    _put(game / A_NAME, 3, 17, "Terrain.ff9mesh", _mesh_bytes(300, 2139))
    _put(game / B_NAME, 20, 5, "Terrain.ff9mesh", _mesh_bytes(200, 900))
    return game


def _doc(game, tmp_path, **kw):
    return WD.WorldDoc(pick_palette("dark"), game_path_fn=lambda explicit=None: game,
                       drafts_root=tmp_path / "drafts", **kw)


class _Held:
    """threading.Thread, held: the worker runs only when the test says its scan lands."""
    started = None

    def __init__(self, target, args=(), daemon=None):
        self.go = lambda: target(*args)

    def start(self):
        _Held.started.append(self.go)


# ------------------------------------------------------------------ a folder picked during a scan
def test_a_folder_picked_while_a_scan_runs_is_the_one_painted(app, tmp_path, monkeypatch):
    """Wheel the combo twice quickly: the second pick landed while the first scan ran and was dropped, so the combo
    named B while the atlas painted A -- and Accept and Copy acted on A. The newest pick now runs when the scan lands."""
    game = _game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    a, b = game / A_NAME, game / B_NAME
    assert doc._census.root == a                             # (anti-vacuity: A first, B to pick)
    _Held.started = []
    monkeypatch.setattr(WD.threading, "Thread", _Held)
    doc.refresh()                                            # a scan of A, running
    assert doc._busy and len(_Held.started) == 1
    doc.folder_box.setCurrentIndex(doc.world_index((b, 1)))
    doc._on_folder_pick(doc.folder_box.currentIndex())       # the wheel lands on B mid-scan
    _Held.started.pop(0)()                                   # A's scan lands...
    assert len(_Held.started) == 1, "the pick made during the scan was dropped"
    _Held.started.pop(0)()                                   # ...and B's, started on that landing
    assert doc._census.root == b and doc.folder_box.currentData() == (b, 1)
    assert "1 blocks" in doc.summary_lbl.text()


# ------------------------------------------------------------------ the 3D page after a chart-mode switch
@pytest.fixture
def loads(monkeypatch):
    """The panel loads with GL 'available' and records each site it reads (no GL widget is built)."""
    seen = []

    def work(self, site):
        seen.append(site)
        self._busy = False
    monkeypatch.setattr(V, "gl_available", lambda: True)
    monkeypatch.setattr(V.WorldView3DPanel, "_work", work)
    return seen


def test_reentering_3d_after_a_chart_mode_switch_draws_the_folder_shown(app, tmp_path, loads):
    """3D on A, Chart, pick B, 3D: the panel kept A's site (it loaded only when first built, or in 3D mode), and a
    pick read A's facts. Re-entry reloads when what it draws, or the scan it read, moved on -- and only then."""
    game = _game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    a, b = game / A_NAME, game / B_NAME
    doc.set_view_mode("3d", sync=True)
    assert [s.mod_root for s in loads] == [a]
    doc.set_view_mode("chart")
    doc.set_view_mode("3d", sync=True)
    assert len(loads) == 1                                   # nothing moved: no reload
    doc.set_view_mode("chart")
    doc.refresh(folder=(b, 1), sync=True)                    # a folder switch in the chart
    doc.set_view_mode("3d", sync=True)
    assert loads[-1].mod_root == b and doc._view3d.site.mod_root == b
    n = len(loads)
    doc.set_view_mode("chart")
    doc._rescan()                                            # a rescan of the same folder: a new scan
    while doc._busy:
        app.processEvents()
    doc.set_view_mode("3d", sync=True)
    assert len(loads) == n + 1 and loads[-1].mod_root == b


# ------------------------------------------------------------------ the camera across a reload
class _StubView(QWidget):
    """Stands in for the GL view (offscreen has none): records each focus."""
    gl_failed, picked = Signal(str), Signal(object)
    ghost_moved, ghost_dropped = Signal(float, float), Signal(float, float)
    camera_changed, party_moved = Signal(bool), Signal(float, float, float)

    def __init__(self):
        super().__init__()
        self.focused = []

    def set_scene(self, *_a):
        pass

    def focus(self, wx, wz, **_k):
        self.focused.append((wx, wz))

    def set_overlays(self, *_a):
        pass

    def set_ghost(self, *_a):
        pass

    def game_mode(self):
        return False


def test_a_reload_keeps_the_camera_and_a_focus_lands_once(app, monkeypatch):
    """Every reload (an Accept, an Undo, a draw switch) re-focused the camera at dist 160 on the selected block -- and
    in the game camera stood the party on its centre. A focus asked before the view exists lands with its first scene,
    once; a reload never re-focuses."""
    monkeypatch.setattr(V, "WorldView3D", _StubView)
    panel = V.WorldView3DPanel(pick_palette("dark"))
    panel.focus(10.0, -20.0)                                 # entry, before the view exists
    panel._finish(object(), object(), None)                  # its first scene
    assert panel.view.focused == [(10.0, -20.0)]
    panel._finish(object(), object(), None)                  # a reload
    assert panel.view.focused == [(10.0, -20.0)], "a reload re-focused the camera"
    panel.focus(5.0, 6.0)                                    # a later entry: at once
    panel._finish(object(), object(), None)
    assert panel.view.focused == [(10.0, -20.0), (5.0, 6.0)]


def test_the_tab_focuses_on_entry_never_on_a_reload(app, tmp_path, loads, monkeypatch):
    game = _game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    doc.canvas.select((3, 17))
    doc.set_view_mode("3d", sync=True)
    asked = []
    monkeypatch.setattr(doc._view3d, "focus", lambda wx, wz: asked.append((wx, wz)))
    doc._load_view3d(sync=True)                              # what an Accept, an Undo, a draw switch does
    assert asked == [], "a reload asked the camera to re-focus"
    doc.set_view_mode("chart")
    doc.set_view_mode("3d", sync=True)                       # entry frames the selection
    assert len(asked) == 1


# ------------------------------------------------------------------ a blank world: declined, and one at a time
class _Runner:
    """world-blank's runner, held: its end comes when the test says."""

    def __init__(self):
        self.jobs = []

    def start(self, argv, cwd, done):
        self.jobs.append(done)

    def kill(self):
        pass

    def busy(self):
        return bool(self.jobs)


def test_declining_a_blank_world_puts_the_combo_back_and_scans_nothing(app, tmp_path):
    """Cancelling "Start a blank world in B…" rescanned and jumped to B's world; only the combo goes back."""
    game = _game(tmp_path)
    run = _Runner()
    doc = _doc(game, tmp_path, blank_runner=run, blank_ask=lambda t, x: False)
    doc.refresh(sync=True)
    a, b = game / A_NAME, game / B_NAME
    shown = doc._census
    new = doc.world_index((b, "new"))
    assert new >= 0
    doc.folder_box.setCurrentIndex(new)
    doc._on_folder_pick(new)
    assert not doc._busy, "declining started a scan"
    assert doc._census is shown and doc._census.root == a, "declining rescanned"
    assert doc.folder_box.currentData() == (a, 1) and run.jobs == []


def test_a_blank_world_start_is_one_at_a_time_and_locks_the_folder_box(app, tmp_path):
    game = _game(tmp_path)
    run = _Runner()
    doc = _doc(game, tmp_path, blank_runner=run, blank_ask=lambda t, x: True)
    doc.refresh(sync=True)
    a, b = game / A_NAME, game / B_NAME
    doc.start_blank(b, sync=True)
    assert len(run.jobs) == 1 and not doc.folder_box.isEnabled()
    doc._on_bar_hold(False)                                  # a lock pass while it runs keeps the box locked
    assert not doc.folder_box.isEnabled()
    doc.start_blank(a, sync=True)                            # a second start while the first runs
    assert len(run.jobs) == 1, "a second world-blank started under the first"
    assert doc.folder_box.currentData() == (a, 1)
    run.jobs.pop()(1, "refused (pinned)")                    # the job ends (no report: a refusal)
    assert doc.folder_box.isEnabled() and not doc._blank_running


# ------------------------------------------------------------------ the Copy button's restore
def test_the_copy_restore_has_a_context_and_names_what_is_there_when_it_fires(app, tmp_path, monkeypatch):
    """The restore captured its label at copy time (a 3D pick inside 1.4 s got "Copy centre coords" back) and had no
    context object (a tab closed in between fired into a dead button)."""
    shots = []

    class Timer:
        @staticmethod
        def singleShot(*a):
            shots.append(a)
    monkeypatch.setattr(WD, "QTimer", Timer)
    game = _game(tmp_path)
    doc = _doc(game, tmp_path)
    doc.refresh(sync=True)
    doc.canvas.select((3, 17))
    doc._copy_coords()
    assert doc.copy_btn.text() == "Copied ✓"
    fire = shots[-1][-1]
    doc._on_pick(((1000.0, 0.0, -500.0), "Terrain"))         # a 3D pick inside the 1.4 s
    fire()
    assert doc.copy_btn.text() == "Copy position"
    assert shots[-1][1] is doc.copy_btn, "the restore timer has no context object"
    doc._copy_coords()                                       # the plain lane: its own label comes back
    doc._on_select((3, 17))
    doc._copy_coords()
    shots[-1][-1]()
    assert doc.copy_btn.text() == "Copy centre coords"

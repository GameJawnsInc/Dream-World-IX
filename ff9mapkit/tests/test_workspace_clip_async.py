"""Fences for the ASYNC edges of the clip player -- three lifecycle bugs where a correct mechanism was
left half-run by an interruption:

  * leaving the Models tab mid-fill superseded the fill WITHOUT disarming, and a superseded fill emits
    nothing ever again -- so coming back found the strip on "Rendering N of M" for good
    (``ClipPlayer.resume`` from ``ModelsDoc.showEvent``);
  * a clock started DURING a fill runs at the no-meta 30fps, and the strided meta that lands at
    ``clipDone`` (15fps for a >60-frame clip) never re-timed it (``_finish_clip``);
  * a build that failed because the game path was not set yet became a REMEMBERED miss for the whole
    session, with no way to forget it (transient failures are not memoised; ``invalidate()``).

Headless (offscreen). No full Workspace: a light ClipPlayer host, or the Models doc alone with service
doubles. Every cache read is pinned to ``tmp_path`` and no service double can reach a worker thread or
this machine's install.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QObject, Signal                            # noqa: E402
from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget     # noqa: E402

from ff9mapkit.config import ConfigError                              # noqa: E402
from ff9mapkit.editor.theme import pick_palette                       # noqa: E402
from ff9mapkit.models import thumbcache                               # noqa: E402
from ff9mapkit.workspace import anim, animframes, clipplayer         # noqa: E402

_VIV = "GEO_MAIN_F0_VIV"
_STAND = 148


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def pin_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path))
    return tmp_path


@pytest.fixture
def thumbs_on(monkeypatch):
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "0")


@pytest.fixture
def motion_on():
    was = anim.enabled()
    anim.set_enabled(True)
    yield
    anim.set_enabled(was)


class _StubAnimFrames(QObject):
    """The service surface with no worker and no install reach."""

    clipPlanned = Signal(str, int, int)
    frameReady = Signal(str, int, int, str)
    clipDone = Signal(str, int)
    clipMissed = Signal(str, int, str)

    def __init__(self):
        super().__init__()
        self.requests, self.supersedes, self.invalidates = [], 0, 0
        self.warm, self.frames, self.misses = {}, {}, {}

    def cached_frame(self, geo, anim_id, frame):
        return self.frames.get((str(geo), int(anim_id), int(frame)))

    def cached_meta(self, geo, anim_id):
        return self.warm.get((str(geo), int(anim_id)))

    def missed_reason(self, geo, anim_id):
        return self.misses.get((str(geo), int(anim_id)))

    def request_clip(self, geo, anim_id):
        self.requests.append((str(geo), int(anim_id)))
        return self.warm.get((str(geo), int(anim_id)))

    def supersede(self):
        self.supersedes += 1

    def invalidate(self):
        self.invalidates += 1
        self.misses.clear()
        self.supersede()

    def hold(self):
        pass

    def release(self):
        pass


class _Host(clipplayer.ClipPlayer, QWidget):
    """The smallest ClipPlayer host: the two hooks, and a transport to drive."""

    def __init__(self, svc):
        super().__init__()
        self.pal = pick_palette("dark")
        self.painted = []
        self._init_player(svc)
        lay = QVBoxLayout(self)
        lay.addWidget(self._build_transport())
        lay.addWidget(self.anim_foot)

    def _set_detail_image(self, png):
        self.painted.append(png)


@pytest.fixture
def doc(app, pin_cache, monkeypatch):
    from ff9mapkit.editor import jobs
    from ff9mapkit.workspace.modelsdoc import ModelsDoc
    from tests.test_anim_preview import _StubThumbs
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)   # never this machine's install
    anims = _StubAnimFrames()
    d = ModelsDoc(pick_palette("dark"), ".", run=lambda *a, **k: True,
                  model_thumbs=_StubThumbs(), anim_frames=anims)
    d._anim_svc = anims
    yield d
    d.hide()
    d.deleteLater()


def _arm_vivi_stand(doc):
    doc.search.setText(_VIV)
    doc.listw.setCurrentRow(0)
    assert doc._current is not None and doc._current.name == _VIV
    for i in range(doc.clip_list.count()):
        if doc.clip_list.item(i).data(0x0100) == _STAND:       # Qt.ItemDataRole.UserRole
            doc.clip_list.setCurrentRow(i)
            break
    assert doc._armed == (_VIV, _STAND)


# ------------------------------------------------------------------ clipplayer: leave mid-fill, come back
def test_coming_back_to_the_models_tab_resumes_a_fill_the_hide_cancelled(doc, app, thumbs_on):
    """The hide supersedes the fill and keeps the clip ARMED (its row stays selected) -- so the show
    must re-arm it, or the strip says 'Rendering 2 of 45' until the user picks another clip."""
    doc.show()
    app.processEvents()
    _arm_vivi_stand(doc)
    svc = doc._anim_svc
    svc.clipPlanned.emit(_VIV, _STAND, 45)
    svc.frameReady.emit(_VIV, _STAND, 0, "f0.png")
    svc.frameReady.emit(_VIV, _STAND, 1, "f1.png")
    assert "2 of 45" in doc.anim_note.text()
    doc.hide()
    app.processEvents()
    asked = len(svc.requests)
    doc.show()
    app.processEvents()
    assert len(svc.requests) == asked + 1, "the cancelled fill must be asked for again on return"
    assert svc.requests[-1] == (_VIV, _STAND) and doc._armed == (_VIV, _STAND)
    assert doc._filling and doc._seq == [], "the re-armed fill streams from frame 0 again"
    svc.frameReady.emit(_VIV, _STAND, 0, "f0.png")
    assert [p for _f, p in doc._seq] == ["f0.png"], "...and its frames land on the strip"


def test_coming_back_leaves_a_finished_clip_alone(doc, app, thumbs_on):
    """resume() re-arms ONLY a cancelled fill: a whole clip must not be re-requested on every show."""
    doc.show()
    app.processEvents()
    _arm_vivi_stand(doc)
    svc = doc._anim_svc
    svc.frameReady.emit(_VIV, _STAND, 0, "f0.png")
    svc.frameReady.emit(_VIV, _STAND, 1, "f1.png")
    svc.warm[(_VIV, _STAND)] = {"rendered_frames": [0, 1], "fps": 30.0, "stride": 1,
                                "frame_count": 2, "sample_rate": 30.0}
    svc.clipDone.emit(_VIV, _STAND)
    doc.hide()
    app.processEvents()
    asked = len(svc.requests)
    doc.show()
    app.processEvents()
    assert len(svc.requests) == asked, "a finished clip is not re-filled by a tab switch"
    assert len(doc._seq) == 2 and not doc._filling


# ------------------------------------------------------------------ clipplayer: a strided clip re-times
def test_a_clock_started_mid_fill_is_retimed_to_the_strided_rate(app, thumbs_on, motion_on):
    """A cold >60-frame clip autoplays at the no-meta 30fps while it streams; the meta at clipDone says
    15fps. The RUNNING clock must pick that up, not only the next play/speed click."""
    svc = _StubAnimFrames()
    host = _Host(svc)
    host.arm_clip(_VIV, _STAND)
    assert host._filling
    svc.frameReady.emit(_VIV, _STAND, 0, "f0.png")
    svc.frameReady.emit(_VIV, _STAND, 2, "f2.png")
    assert host._play_timer.isActive(), "two frames autoplay with motion on"
    assert host._play_timer.interval() == 33
    svc.warm[(_VIV, _STAND)] = {"rendered_frames": [0, 2], "fps": 15.0, "stride": 2,
                                "frame_count": 4, "sample_rate": 30.0}
    svc.clipDone.emit(_VIV, _STAND)
    assert host._play_timer.isActive(), "a finished fill keeps playing"
    assert host._play_timer.interval() == host._play_interval() == 67, \
        "the running clock must re-time to the strided 15fps the meta reports"
    host.stop_playback()


# ------------------------------------------------------------------ animframes: transient misses
def _wait_worker(svc):
    w = svc._worker
    if w is not None:
        w.join(timeout=10)


def test_a_build_with_no_game_path_is_said_but_not_remembered(app, pin_cache, thumbs_on, monkeypatch):
    """Trying a clip before setting the game path must not poison it for the rest of the session."""
    def _no_game(*a, **k):
        raise ConfigError("Could not locate the Final Fantasy IX install folder")
    monkeypatch.setattr(thumbcache, "build_anim_clip", _no_game)
    svc = animframes.AnimFrameService()
    missed, done = [], []
    svc.clipMissed.connect(lambda *a: missed.append(a))
    svc.clipDone.connect(lambda *a: done.append(a))
    svc.request_clip(_VIV, _STAND)
    _wait_worker(svc)
    app.processEvents()
    assert missed and "ConfigError" in missed[0][2], "the failure is still SAID, with its reason"
    assert svc.missed_reason(_VIV, _STAND) is None, "...but a transient failure is not remembered"

    monkeypatch.setattr(thumbcache, "build_anim_clip",
                        lambda *a, **k: {"rendered_frames": [0], "fps": 30.0, "stride": 1})
    svc.request_clip(_VIV, _STAND)
    _wait_worker(svc)
    app.processEvents()
    assert done == [(_VIV, _STAND)], "once the path is set the same clip must build"


def test_a_real_miss_is_still_remembered(app, pin_cache, thumbs_on, monkeypatch):
    """The transient carve-out is NARROW: a clip that genuinely cannot render keeps no retry storm."""
    def _bad(*a, **k):
        raise ValueError("bad clip")
    monkeypatch.setattr(thumbcache, "build_anim_clip", _bad)
    svc = animframes.AnimFrameService()
    svc.request_clip(_VIV, _STAND)
    _wait_worker(svc)
    app.processEvents()
    assert "ValueError" in (svc.missed_reason(_VIV, _STAND) or "")


def test_invalidate_forgets_misses_and_the_worker_memo(app, pin_cache, thumbs_on, monkeypatch):
    monkeypatch.setattr(thumbcache, "build_anim_clip", lambda *a, **k: None)
    svc = animframes.AnimFrameService()
    svc.request_clip(_VIV, _STAND)
    _wait_worker(svc)
    app.processEvents()
    assert svc.missed_reason(_VIV, _STAND), "precondition: a remembered miss"
    old_ctx, gen = svc._ctx, svc._gen
    old_ctx["env5"] = None                       # a memoised 'no p0data5' -- the other sticky miss
    svc.invalidate()
    assert svc.missed_reason(_VIV, _STAND) is None
    assert svc._ctx is not old_ctx and "env5" not in svc._ctx, "the install memo starts fresh"
    assert svc._stale(gen), "a fill in flight is cancelled"
    started = []
    monkeypatch.setattr(svc, "_start_worker", lambda: started.append(True))
    svc.request_clip(_VIV, _STAND)
    assert started, "a forgotten miss is built again on the next arm"


def test_clearing_the_preview_cache_invalidates_the_clip_service(doc, monkeypatch):
    """THE CALL-SITE LAW: invalidate() is spent by the Models tab's 'Clear the preview cache'."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(thumbcache, "clear_preview_cache", lambda *a, **k: 0)
    doc._anim_svc.misses[(_VIV, _STAND)] = "stale"
    doc.on_clear_cache()
    assert doc._anim_svc.invalidates == 1
    assert doc._anim_svc.missed_reason(_VIV, _STAND) is None


# --------------------------------------------------------------------------- the review of batch 4
def test_transient_means_the_moment_not_a_missing_file():
    from ff9mapkit.workspace import animframes
    assert issubclass(PermissionError, animframes._TRANSIENT)
    assert not issubclass(FileNotFoundError, animframes._TRANSIENT),         "the install's permanent 'cannot be previewed' must stay remembered"


def test_a_cancelled_builds_late_frame_never_lands_in_the_resumed_fill(doc, app, thumbs_on):
    """resume() re-arms the SAME clip, so the identity fence cannot drop the cancelled build's late frame:
    the sequence itself must refuse a frame out of order."""
    doc.show()
    app.processEvents()
    _arm_vivi_stand(doc)
    svc = doc._anim_svc
    svc.clipPlanned.emit(_VIV, _STAND, 45)
    svc.frameReady.emit(_VIV, _STAND, 0, "f0.png")
    doc.hide()
    app.processEvents()
    doc.show()
    app.processEvents()                                    # resume(): _seq is empty again
    svc.frameReady.emit(_VIV, _STAND, 7, "old7.png")       # the old build's frame 7, late
    svc.frameReady.emit(_VIV, _STAND, 0, "f0.png")
    svc.frameReady.emit(_VIV, _STAND, 1, "f1.png")
    svc.frameReady.emit(_VIV, _STAND, 1, "dup1.png")       # a repeat is not progress either
    assert [p for _f, p in doc._seq] == ["f0.png", "f1.png"]

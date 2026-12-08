"""Fences for the media-area GUI-audit batch: Battle, Models, Sounds (+ its player tiers), Cutscene and
Trace tabs. One fence per fixed row; each was proven to FAIL on the unfixed file.

Offscreen and behaviour-only (no width claim). Nothing here reaches the developer's machine: every
doc is built over seams/doubles, every path is under ``tmp_path``, the thumbs gate stays shut, no
audio device opens (``FF9MAPKIT_NO_AUDIO`` + the ``player_factory`` seam), and the one real QProcess
start aims at a program that does not exist under ``tmp_path``.
"""
from __future__ import annotations

import functools
import os
import tomllib

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
os.environ.setdefault("FF9MAPKIT_NO_AUDIO", "1")

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, Signal   # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit                       # noqa: E402

from ff9mapkit import catalog                                               # noqa: E402
from ff9mapkit.editor.theme import pick_palette                             # noqa: E402
from ff9mapkit.workspace import audioplay, battledoc, modelcards, modelsdoc  # noqa: E402
from ff9mapkit.workspace.battledoc import BattleDoc                         # noqa: E402

from tests.test_cutscenedoc import FIELD_TOML, _mesh_bytes                        # noqa: E402
from tests.test_workspace_sounds import FakePlayer, make_doc                      # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch, qt_drain):
    """No kit-cache read/write escapes the tmp tree; widgets die parked (THE GC-CHILD LAW)."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "kitdata"))
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_restage_timer", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


class _Box:
    """A QMessageBox stand-in (name-swapped into the module): records, never blocks."""
    StandardButton = type("SB", (), {"Yes": 1, "No": 0})
    calls = []

    @classmethod
    def warning(cls, *a, **k):
        cls.calls.append(("warning", a))

    @classmethod
    def information(cls, *a, **k):
        cls.calls.append(("information", a))

    @classmethod
    def question(cls, *a, **k):
        cls.calls.append(("question", a))
        return cls.StandardButton.Yes


@pytest.fixture
def box(monkeypatch):
    _Box.calls = []
    return _Box


# ============================================================================== battledoc ===
def test_battle_pick_filter_then_enter_returns_the_first_match(app, monkeypatch):
    """Typing in the Filter box refilled the list with clear()+addItems, which drops the current row:
    Filter -> Enter (OK) returned None, so the pick silently did nothing."""
    from PySide6.QtWidgets import QDialog

    class _TypeThenOk(QDialog):
        def exec(self):
            self.findChild(QLineEdit).setText("b013")
            return QDialog.DialogCode.Accepted

    monkeypatch.setattr(battledoc, "QDialog", _TypeThenOk)
    doc = BattleDoc(pick_palette("dark"))
    assert doc._choose("Battle backgrounds", ["BBG_B001", "BBG_B013", "BBG_B020"]) == "BBG_B013"


def test_battle_install_list_failure_restores_only_its_own_cursor(app, monkeypatch, box):
    """The install-list read restored the override cursor TWICE on a failure (except + finally),
    popping a cursor some other code had pushed."""
    from PySide6.QtGui import QCursor
    monkeypatch.setattr(battledoc, "QMessageBox", box)
    doc = BattleDoc(pick_palette("dark"))
    QApplication.setOverrideCursor(QCursor(Qt.CursorShape.BusyCursor))     # someone else's
    try:
        def _boom():
            raise RuntimeError("no install")
        doc._pick_install_list("Battle backgrounds", _boom, QLineEdit(), "bbg")
        import time                                    # the read runs on a worker now (batch 7): its warning
        deadline = time.monotonic() + 5                # is queued back to the GUI thread
        while not box.calls and time.monotonic() < deadline:
            QApplication.processEvents()
            time.sleep(0.01)
        held = QApplication.overrideCursor()
        assert held is not None and held.shape() == Qt.CursorShape.BusyCursor, \
            "the failure path popped an override cursor it never pushed"
        assert box.calls and box.calls[0][0] == "warning"
    finally:
        while QApplication.overrideCursor() is not None:
            QApplication.restoreOverrideCursor()


def test_battle_load_refuses_a_non_table_battlemap(app, tmp_path, monkeypatch, box):
    """``battlemap = 5`` passed the presence check and then raised inside load (bm.get on an int) --
    a slot exception: nothing opened and nothing was said."""
    monkeypatch.setattr(battledoc, "QMessageBox", box)
    p = tmp_path / "bad.battle.toml"
    p.write_text("battlemap = 5\n", encoding="utf-8")
    doc = BattleDoc(pick_palette("dark"))
    assert doc.load(str(p)) is False
    assert box.calls and "[battlemap] must be a table" in box.calls[0][1][2]


# ============================================================================== modelsdoc ===
class _StubThumbs(QObject):
    ready = Signal(str, str)
    missed = Signal(str)

    def cached(self, name):
        return None

    def request(self, name):
        return None

    def bulk_pending(self):
        return 0

    def cancel_bulk(self):
        pass

    def invalidate(self):
        pass


@pytest.fixture
def mdoc(app, monkeypatch):
    from ff9mapkit.editor import jobs
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)   # never this machine's install
    return modelsdoc.ModelsDoc(pick_palette("dark"), ".", run=lambda *a, **k: True, model_thumbs=_StubThumbs())


def _picker_returning(name, opened):
    class _Picker(modelcards.ModelCardPicker):
        def exec(self):
            opened.append(self)
            self.result = name
            return 1
    return _Picker


def test_models_card_pick_widens_the_tab_filter_to_show_it(mdoc, monkeypatch):
    """A card picked under the picker's OWN filters (here: a monster while the tab browses MAIN) left the
    tab's list empty -- the exact-name search found nothing in the tab's narrower group."""
    mon = catalog.models(None, group="MON")[0].name
    mdoc.group.setCurrentIndex(1)                                   # Characters (MAIN)
    mdoc.no_geo.setChecked(True)                                    # the author's own filter
    monkeypatch.setattr(modelcards, "ModelCardPicker", _picker_returning(mon, []))
    mdoc.on_cards()
    cur = mdoc.listw.currentItem()
    assert cur is not None and cur.data(Qt.ItemDataRole.UserRole) == mon, "the pick is not on the list"
    assert mdoc._current is not None and mdoc._current.name == mon
    assert mdoc.no_geo.isChecked(), "widened further than the pick needed (the group alone was enough)"


def test_models_cards_picker_is_released_after_each_open(mdoc, monkeypatch):
    """Every Cards... open leaked a ModelCardPicker (parented to the tab, still wired to the thumbs
    service's ready/missed signals)."""
    import shiboken6
    opened = []
    monkeypatch.setattr(modelcards, "ModelCardPicker", _picker_returning(None, opened))
    mdoc.on_cards()
    assert len(opened) == 1
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not shiboken6.isValid(opened[0]), "the picker outlived its exec()"


def test_models_revert_acts_on_the_folder_that_was_scanned(mdoc, tmp_path, monkeypatch, box):
    """Revert read the Deploy-into box's CURRENT text, but the list was scanned from whatever it said at
    Refresh: Refresh A, retarget to B, Revert -> B's files (a dangling-line row: B's DictionaryPatch)."""
    from ff9mapkit.models import deployed
    a, b = tmp_path / "A", tmp_path / "B"
    a.mkdir()
    b.mkdir()
    entry = {"name": "GEO_X", "geo_id": 6000}
    reverted = []
    monkeypatch.setattr(deployed, "scan_mod", lambda mod: [dict(entry)])
    monkeypatch.setattr(deployed, "describe", lambda e: "GEO_X  ·  mint 6000")
    monkeypatch.setattr(deployed, "next_mint_id", lambda mod, floor: floor)
    monkeypatch.setattr(deployed, "revert_entry",
                        lambda mod, e: reverted.append(str(mod)) or {"removed": [], "directive_removed": False})
    monkeypatch.setattr(modelsdoc, "QMessageBox", box)
    mdoc.mdl_mod.setText(str(a))
    mdoc.on_deployed_refresh()
    mdoc.dep_list.setCurrentRow(0)
    mdoc.mdl_mod.setText(str(b))                                    # retargeted, NOT refreshed
    mdoc.on_deployed_revert()
    assert reverted == [str(a)], f"reverted in {reverted}, but the row was scanned from {a}"


# ============================================================================== audioplay ===
def test_ffplay_that_cannot_start_stays_stopped_and_says_so(app, tmp_path):
    """FailedToStart fires errorOccurred INSIDE QProcess.start(): _on_error stopped and reported, then
    _start carried on into PLAYING with a clock ticking over no child."""
    clip = tmp_path / "x.ogg"
    clip.write_bytes(b"OggS")
    p = audioplay.FfplayPlayer(tmp_path / "no-such-dir" / "ffplay.exe")
    said, states = [], []
    p.failed.connect(said.append)
    p.stateChanged.connect(states.append)
    p.load(clip, duration_ms=1000)
    p.play()
    assert said, "the start failure was not reported"
    assert p.state() == audioplay.STOPPED and audioplay.PLAYING not in states, \
        "a child that never started reads as PLAYING"
    assert not p._tick.isActive(), "the position clock runs over no child"
    p.shutdown()


# ============================================================================== soundsdoc ===
class _FailingPlayer(FakePlayer):
    """An inline player whose play() fails synchronously (ffplay that would not start)."""

    def play(self):
        self.log.append(("play",))
        self.failed.emit("ffplay could not be started.")
        self._set_state(audioplay.STOPPED)


def test_a_failed_play_keeps_its_sentence(app, tmp_path):
    """_play() said "Playing..." AFTER p.play() whatever happened -- burying the failure's own text."""
    d = make_doc(tmp_path, player=_FailingPlayer)
    try:
        d.select("music", 9)
        d.play_btn.click()
        assert "Playback failed" in d.note.text(), d.note.text()
    finally:
        d.shutdown()
        d.close()


def test_play_on_select_refuses_an_outside_player(app, tmp_path):
    """With the system-player tier, Play on select opened a system window for every row arrowed past."""
    d = make_doc(tmp_path, player=functools.partial(FakePlayer, inline=False))
    try:
        d.autoplay.setChecked(True)
        assert d.t_players == [], "ticking the box must not build the player (it stays lazy)"
        d.select("sfx", 633)                                        # the first audition builds it...
        d.select("sfx", 108)
        assert ("play",) not in d.t_players[0].log, "selecting a row opened the system player"
        assert not d.autoplay.isChecked() and not d.autoplay.isEnabled(), \
            "an outside player cannot audition on select"
        assert "in-app playback" in d.autoplay.toolTip()
    finally:
        d.shutdown()
        d.close()


def test_play_on_select_is_refused_at_the_tick_once_the_outside_player_exists(app, tmp_path):
    d = make_doc(tmp_path, player=functools.partial(FakePlayer, inline=False))
    try:
        d.select("sfx", 633)
        d.play_btn.click()                                          # the BUTTON plays on any tier
        assert d.t_players[0].log[-1] == ("play",)
        d.autoplay.setChecked(True)
        assert not d.autoplay.isChecked() and not d.autoplay.isEnabled()
    finally:
        d.shutdown()
        d.close()


def test_play_on_select_still_auditions_with_an_inline_player(app, tmp_path):
    """The guard is tier-scoped: the in-app player keeps the feature."""
    d = make_doc(tmp_path)
    try:
        d.autoplay.setChecked(True)
        assert d.autoplay.isChecked() and d.autoplay.isEnabled()
        d.select("sfx", 633)
        assert d.t_players[0].log[-1] == ("play",)
    finally:
        d.shutdown()
        d.close()


# ============================================================================= cutscenedoc ===
_SIX = FIELD_TOML.replace("""steps = [
  { say = "Dusk falls over the glen." },
  { wait = 30 },
]""", "steps = [\n" + "".join(f"  {{ wait = {n} }},\n" for n in (10, 11, 12, 13, 14, 15)) + "]")


@pytest.fixture
def cdoc(app, tmp_path):
    from ff9mapkit.workspace.cutscenedoc import CutsceneDoc
    assert _SIX != FIELD_TOML, "the fixture's scene #1 changed shape -- re-aim _SIX"
    d = CutsceneDoc(pick_palette("dark"))
    p = tmp_path / "GLEN.field.toml"
    p.write_text(_SIX, encoding="utf-8")
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    d.show_field("GLEN", tomllib.loads(_SIX), p)
    d.rail.setCurrentRow(1)                                         # scene #1: wait 10..15
    yield d
    d.hide()
    d.instruments.setParent(None)


def _sel_wait(d):
    return d._steps()[d._selected_step]["wait"] if d._selected_step is not None else None


def test_cutscene_delete_before_the_selection_keeps_the_same_step(cdoc):
    cdoc._selected_step = 4                                         # wait 14
    cdoc._del_step(1)                                               # removes wait 11
    assert _sel_wait(cdoc) == 14, "the selection landed on a different step"


def test_cutscene_move_of_the_neighbour_keeps_the_same_step(cdoc):
    cdoc._selected_step = 3                                         # wait 13
    cdoc._move_step(2, +1)                                          # wait 12 swaps past it
    assert [s["wait"] for s in cdoc._steps()][2:4] == [13, 12]
    assert _sel_wait(cdoc) == 13, "the selection stayed on the row number, not the step"
    cdoc._move_step(3, -1)                                          # ...and back, from below
    assert _sel_wait(cdoc) == 13


# =============================================================================== tracedoc ===
def test_trace_generate_with_a_vanished_snip_asks_to_attach_it_again(app, tmp_path, monkeypatch):
    """The snip PNG moved/deleted after it was attached: the compose's OSError was blamed on an
    unwritable photo folder ("Put the photo in a folder you can write to")."""
    pytest.importorskip("PIL")
    from tests.test_workspace_tracedoc import _snip_doc
    doc, run, snip = _snip_doc(app, tmp_path, monkeypatch)
    doc.id_box.setText("30777")
    monkeypatch.setattr(doc, "_ask_out", lambda: str(tmp_path))
    snip.unlink()
    doc.on_generate()
    assert run.calls == [] and doc._project is None
    text = doc.status.text()
    assert "attach it again" in text and "folder you can write to" not in text, text
    assert doc.status.property("state") == "error"

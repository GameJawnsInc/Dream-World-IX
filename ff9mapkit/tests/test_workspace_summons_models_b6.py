"""Fences for GUI audit batch 6, lane summons_models: the Summons tab's unsaved recolour (Open and window
close both ask now), its job buttons that ran a spec file the tab never opened, and the Models tab's
Import, whose ``--like <selection>`` overrode the .glb's own source stamp. One fence per fixed row; each
was proven to FAIL on the unfixed file.

Offscreen and behaviour-only (no width claim). Nothing here reaches the developer's machine: the
Summons tab is the doubles-wired one ``test_workspace_summons`` owns (install read, job runner and
every dialog answered under ``tmp_path``), the Models tab runs a recording runner with the thumbs gate
shut and ``detect_game_mod`` pinned, every prompt is an instance seam stubbed here, and the one real
Workspace has its close guards read with a stubbed ``_confirm``.
"""
from __future__ import annotations

import os
import sys

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtCore import QObject, Signal                                  # noqa: E402
from PySide6.QtGui import QCloseEvent                                       # noqa: E402
from PySide6.QtWidgets import QApplication                                  # noqa: E402

from ff9mapkit import catalog                                               # noqa: E402
from ff9mapkit.editor.theme import pick_palette                             # noqa: E402
from ff9mapkit.models import _gltf_io                                       # noqa: E402
from ff9mapkit.workspace import modelsdoc, summonscan                       # noqa: E402

from tests import test_workspace_summons as TS                              # noqa: E402

RAMUH, SHIVA = TS.RAMUH, TS.SHIVA


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """No kit-cache read/write escapes the tmp tree."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "kitdata"))


@pytest.fixture
def sdoc(app, tmp_path):
    d = TS.make_doc(tmp_path)
    d.resize(1000, 760)
    d.show()
    app.processEvents()
    yield d
    d.close()


def _recolour(doc, hue=40.0):
    TS._pick(doc, "creature.part0")
    doc.hue_spin.setValue(hue)
    assert doc.model().dirty and doc.save_btn.text() == "Save spec *"


def _hand_spec(ld) -> str:
    """A spec somebody else wrote for this container: it names one palette and rotates it."""
    return ('[reskin]\neffect = %d\nexpect_sha256 = "%s"\n[[reskin.target]]\nname = "creature.part0"\n'
            'hue_rotate = 25.0\n' % (ld.effect, ld.sha256))


# ======================================================== B1: Open spec over an unsaved recolour ===
def test_open_over_an_unsaved_recolour_asks_and_no_keeps_the_rows(sdoc):
    """Open spec replaced dirty recolour rows without a word."""
    sdoc.select(RAMUH)
    sdoc.t_spec.parent.mkdir(parents=True, exist_ok=True)
    sdoc.t_spec.write_text(_hand_spec(sdoc.loaded()), encoding="utf-8")
    _recolour(sdoc)
    kept = [r.key for r in sdoc.model().rows]
    asked = []
    sdoc._ask_drop_rows = lambda effect, spec: asked.append((effect, spec)) or False   # the instance seam
    assert not sdoc.open_spec(str(sdoc.t_spec)), "No must keep the rows"
    assert asked == [("Ramuh (full)", sdoc.t_spec.name)], "the question names the effect and the file"
    assert [r.key for r in sdoc.model().rows] == kept and sdoc.model().dirty
    assert "Not opened" in sdoc.spec_status.text()
    sdoc._ask_drop_rows = lambda effect, spec: asked.append((effect, spec)) or True
    assert sdoc.open_spec(str(sdoc.t_spec)), "Yes drops them and opens the file"
    assert len(asked) == 2 and not sdoc.model().dirty
    rows = {r.name: r for r in sdoc.model().rows}
    assert rows["creature.part0"].hue_rotate == 25.0, "the rows are the opened file's"


def test_open_with_clean_rows_or_an_unreadable_file_does_not_ask(sdoc):
    """The question is owed only when an Open would really replace unsaved rows."""
    sdoc.select(RAMUH)
    sdoc.t_spec.parent.mkdir(parents=True, exist_ok=True)
    sdoc.t_spec.write_text(_hand_spec(sdoc.loaded()), encoding="utf-8")
    sdoc._ask_drop_rows = lambda *a: pytest.fail("clean rows: nothing to lose, no question")
    assert sdoc.open_spec(str(sdoc.t_spec))
    _recolour(sdoc)
    bad = sdoc.t_spec.with_name("broken_reskin.toml")
    bad.write_text("[reskin\n", encoding="utf-8")
    assert not sdoc.open_spec(str(bad)), "an unreadable file replaces nothing, so it asks nothing"
    assert sdoc.model().dirty


def test_has_unsaved_covers_every_effect_this_session(sdoc):
    """The rows of an effect browsed away from still live only in memory."""
    assert not sdoc.has_unsaved() and sdoc.unsaved_effects() == []
    sdoc.select(RAMUH)
    _recolour(sdoc)
    sdoc.select(SHIVA)
    assert sdoc.has_unsaved() and sdoc.unsaved_effects() == ["Ramuh (full)"]
    sdoc.select(RAMUH)
    assert sdoc.save_spec()
    assert not sdoc.has_unsaved()


@pytest.fixture
def win(app):
    from ff9mapkit.workspace import anim
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    w.world_doc.shutdown = lambda: None
    w.show()
    app.processEvents()
    yield w
    w.close()                                           # offscreen again by now: the guards ask nothing


def test_closing_the_window_asks_about_an_unsaved_recolour(win, tmp_path, monkeypatch):
    """Window close never asked the Summons tab: its recolour rows went with the process."""
    sd = win.summons_doc
    TS.rewire(sd, tmp_path)
    sd.select(RAMUH)
    _recolour(sd)
    asked = []
    # a context, not the test's monkeypatch: the autouse fixture made that one BEFORE ``win``, so it
    # would unwind only AFTER the teardown close -- which would then read these pins
    with monkeypatch.context() as mp:
        mp.setenv("QT_QPA_PLATFORM", "windows")         # read by the guards only: the app is already built
        mp.setattr(win, "_confirm", lambda title, text: asked.append((title, text)) or False)
        ev = QCloseEvent()
        win.closeEvent(ev)
        assert not ev.isAccepted(), "Cancel keeps the window and the unsaved recolour"
        assert len(asked) == 1 and "Summons" in asked[0][1] and "Ramuh (full)" in asked[0][1]
        mp.setattr(win, "_confirm", lambda title, text: asked.append((title, text)) or True)
        ev = QCloseEvent()
        win.closeEvent(ev)
        assert ev.isAccepted()


def test_closing_over_saved_rows_does_not_ask_about_summons(win, tmp_path, monkeypatch):
    sd = win.summons_doc
    TS.rewire(sd, tmp_path)
    sd.select(RAMUH)
    _recolour(sd)
    assert sd.save_spec()
    asked = []
    with monkeypatch.context() as mp:
        mp.setenv("QT_QPA_PLATFORM", "windows")
        mp.setattr(win, "_confirm", lambda title, text: asked.append(text) or False)
        ev = QCloseEvent()
        win.closeEvent(ev)
        assert ev.isAccepted() and not any("Summons" in t for t in asked)


# ============================================ B2: a job button on a spec file the tab never opened ===
def test_a_clean_effect_never_runs_a_spec_file_it_did_not_open(sdoc, tmp_path):
    """Pick a new effect when its efNNN_reskin.toml already sits in the spec folder, press Deploy: the
    clean rows skipped the save, so the CLI ran (and deployed) that old file the tab never showed."""
    specs = tmp_path / "specs"
    sdoc._ask_save_path = lambda suggested: str(specs / summonscan.default_spec_name(SHIVA))
    sdoc.select(SHIVA)
    assert sdoc.save_spec(ask=True)                     # sets the session's spec folder
    sdoc.select(RAMUH)                                  # first show: its path defaults into that folder
    old = specs / summonscan.default_spec_name(RAMUH)
    assert sdoc.spec_edit.text() == str(old)
    old.write_text(_hand_spec(sdoc.loaded()), encoding="utf-8")   # a spec from another session
    before = old.read_text(encoding="utf-8")
    assert not sdoc.model().dirty
    assert not sdoc.run_action("deploy"), "it ran a spec the tab never opened"
    assert sdoc.t_run.jobs == []
    assert "already exists" in sdoc.spec_status.text() and sdoc.spec_status.property("state") == "error"
    assert old.read_text(encoding="utf-8") == before, "...and Save did not replace it either"
    # opened, it is the tab's: a clean run goes straight to the CLI on the file as it stands
    assert sdoc.open_spec(str(old))
    assert sdoc.run_action("plan")
    argv, _kw = sdoc.t_run.jobs[-1]
    assert argv[:6] == [sys.executable, "-m", "ff9mapkit", "summon-reskin", "plan", str(old)]
    assert old.read_text(encoding="utf-8") == before, "an owned, clean spec is run, not rewritten"


def test_owns_is_the_overwrite_refusals_own_test(tmp_path):
    p = tmp_path / "ef186_reskin.toml"
    p.write_text("x", encoding="utf-8")
    assert summonscan.owns(str(p), {str(p).upper()}) and not summonscan.owns(str(p), set())
    assert not summonscan.owns("", {""})
    assert summonscan.overwrite_refusal(p, set()) and not summonscan.overwrite_refusal(p, {str(p)})


# ================================================== B3: Import model vs the .glb's source stamp ===
class _StubThumbs(QObject):
    """The thumbs service double: renders nothing, caches nothing."""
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


class _Runs:
    def __init__(self):
        self.argv = []

    def __call__(self, argv, **kw):
        self.argv.append(list(argv))
        return True


@pytest.fixture
def mdoc(app, monkeypatch, tmp_path):
    from ff9mapkit.editor import jobs
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)   # never this machine's install
    runs = _Runs()
    d = modelsdoc.ModelsDoc(pick_palette("dark"), ".", run=runs, model_thumbs=_StubThumbs())
    d.t_runs = runs
    d._ask_import_target = lambda *a: pytest.fail("no question was owed here")
    mod = tmp_path / "MOD"
    mod.mkdir()
    d.mdl_mod.setText(str(mod))
    yield d
    d.close()
    d.deleteLater()


_A, _B = [m.name for m in catalog.models(None, group="MAIN") if m.field][:2]


def _glb(tmp_path, stamp=None):
    p = tmp_path / ("%s.glb" % (stamp or "foreign"))
    asset = {"version": "2.0"}
    if stamp:
        asset["extras"] = {"ff9_geo": stamp, "ff9_scale": 0.01}
    _gltf_io.write_glb({"asset": asset}, b"", p)
    return p


def _select(doc, name):
    doc.search.setText(name)
    doc.listw.setCurrentItem(doc._items[name])
    assert doc._current is not None and doc._current.name == name


def _import(doc, glb):
    doc.mdl_glb.setText(str(glb))
    n = len(doc.t_runs.argv)
    doc.on_model_import()
    return doc.t_runs.argv[n][3:] if len(doc.t_runs.argv) > n else None


def test_import_passes_like_only_when_the_glb_has_no_stamp(mdoc, tmp_path):
    _select(mdoc, _B)
    mod = mdoc.mdl_mod.text()
    foreign = _glb(tmp_path)
    assert _import(mdoc, foreign) == ["model-import", str(foreign), "--like", _B, "--deploy", mod], \
        "no stamp: the selection is the only answer"
    stamped = _glb(tmp_path, _B)
    assert _import(mdoc, stamped) == ["model-import", str(stamped), "--deploy", mod], \
        "a stamp that agrees needs no --like (the CLI reads it)"


@pytest.mark.parametrize("answer,like", [("stamp", None), ("selected", _B), ("cancel", "no job")])
def test_import_asks_when_the_stamp_names_another_model(mdoc, tmp_path, answer, like):
    """Export A, browse to B, import A.glb: --like B overrode A's stamp and deployed A's mesh over B."""
    _select(mdoc, _B)
    a_glb = _glb(tmp_path, _A)
    asked = []
    pick = {"stamp": _A, "selected": _B, "cancel": None}[answer]
    mdoc._ask_import_target = lambda glb, stamp, selected: asked.append((glb, stamp, selected)) or pick
    argv = _import(mdoc, a_glb)
    assert asked == [(a_glb.name, _A, _B)]
    if like == "no job":
        assert argv is None, "Cancel imports nothing"
    elif like is None:
        assert argv == ["model-import", str(a_glb), "--deploy", mdoc.mdl_mod.text()], "the stamp wins"
    else:
        assert argv == ["model-import", str(a_glb), "--like", like, "--deploy", mdoc.mdl_mod.text()]


def test_the_import_question_defaults_to_the_stamp(mdoc, monkeypatch):
    """The seam's own dialog: Enter (its default button) answers with the .glb's stamp."""
    del mdoc._ask_import_target                         # the real seam, with exec answered by its default
    monkeypatch.setattr(modelsdoc.QMessageBox, "exec", lambda box: box.defaultButton().click() or 0)
    assert mdoc._ask_import_target("A.glb", _A, _B) == _A

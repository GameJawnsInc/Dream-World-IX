"""Fences for GUI audit batch 6, lane summons_models: the Summons tab's unsaved recolour (Open and window
close both ask now), its job buttons that ran a spec file the tab was not showing, and the Models tab's
Import, whose ``--like <selection>`` overrode the .glb's own source stamp. One fence per fixed row (and per
confirmed review finding); each was proven to FAIL on the unfixed file.

Offscreen and behaviour-only (no width claim). Nothing here reaches the developer's machine: the
Summons tab is the doubles-wired one ``test_workspace_summons`` owns (install read, job runner and
every dialog answered under ``tmp_path``), the Models tab runs a recording runner with the thumbs gate
shut and ``detect_game_mod`` pinned, every prompt is an instance seam stubbed here (a seam's own dialog
is read through a QMessageBox SUBCLASS swapped in by name, never a patched Qt class), and the one real
Workspace is built with install discovery pinned to "none found" and has its close guards read with a
stubbed ``_confirm``. Widgets die parked (``qt_drain``, THE GC-CHILD LAW).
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
from PySide6.QtWidgets import QApplication, QMessageBox                     # noqa: E402

from ff9mapkit import catalog                                               # noqa: E402
from ff9mapkit.editor.theme import pick_palette                             # noqa: E402
from ff9mapkit.models import _gltf_io                                       # noqa: E402
from ff9mapkit.workspace import modelsdoc, summonscan, summonsdoc           # noqa: E402

from tests import test_workspace_summons as TS                              # noqa: E402

RAMUH, SHIVA = TS.RAMUH, TS.SHIVA


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch, qt_drain):
    """No kit-cache read/write escapes the tmp tree; widgets die parked (THE GC-CHILD LAW)."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "kitdata"))
    yield
    qt_drain()


class _EnterBox(QMessageBox):
    """A QMessageBox whose exec answers with its DEFAULT button -- Enter, pressed at once. Swapped in by
    NAME (``monkeypatch.setattr(<module>, "QMessageBox", _EnterBox)``), so no Qt class is ever patched."""

    def exec(self):
        b = self.defaultButton()
        assert b is not None, "the question has no default button: Enter would answer nothing"
        b.click()
        return int(self.standardButton(b))      # what QMessageBox.exec returns (NoButton for a custom one)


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


def _hand_spec(ld, hue=25.0) -> str:
    """A spec somebody else wrote for this container: it names one palette and rotates it."""
    return ('[reskin]\neffect = %d\nexpect_sha256 = "%s"\n[[reskin.target]]\nname = "creature.part0"\n'
            'hue_rotate = %.1f\n' % (ld.effect, ld.sha256, hue))


def _keys(rows):
    return [r.key for r in rows]


def _file_keys(doc, path):
    """The rows a spec FILE says, read the way Open reads it."""
    rows, _label = summonscan.read_spec(doc.loaded(), str(path))
    return _keys(rows)


def _retype(doc, path):
    """The user types a path into the spec box (its editingFinished)."""
    doc.spec_edit.setText(str(path))
    doc._on_path_edited()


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


def test_the_drop_rows_question_defaults_to_keeping_them(sdoc, monkeypatch):
    """The seam's own dialog: Enter (its default button) must KEEP the unsaved recolour -- a Yes default
    would drop it on a reflex keypress, and the stubbed-seam fences above could not tell."""
    monkeypatch.setattr(summonsdoc, "QMessageBox", _EnterBox)
    assert sdoc._ask_drop_rows("Ramuh (full)", "ef186_reskin.toml") is False
    # and through Open itself: Enter on the real question leaves the rows and opens nothing
    sdoc.select(RAMUH)
    sdoc.t_spec.parent.mkdir(parents=True, exist_ok=True)
    sdoc.t_spec.write_text(_hand_spec(sdoc.loaded()), encoding="utf-8")
    _recolour(sdoc)
    kept = _keys(sdoc.model().rows)
    assert not sdoc.open_spec(str(sdoc.t_spec))
    assert _keys(sdoc.model().rows) == kept and sdoc.model().dirty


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
def win(app, monkeypatch):
    """A real Workspace that finds NO install: discovery's inputs (env, ~/.ff9mapkit.toml, registry, Steam
    libraries, default folders) are pinned empty, so every ``config.find_game_path`` -- whatever name it
    was imported under -- raises the real "not found" ConfigError. Built on the test's own monkeypatch,
    which unwinds only after the teardown close, so the close reads no install either."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    from ff9mapkit.workspace import anim
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    monkeypatch.delenv("FF9_GAME_PATH", raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for name in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, name, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    w.world_doc.shutdown = lambda: None
    w.show()
    app.processEvents()
    yield w
    w.close()                                           # offscreen again by now: the guards ask nothing


def test_the_window_fixture_reads_no_install(win):
    """The shell fences below build a whole Workspace; constructing it read this machine's FF9 install
    (the review counted 7 ``find_game_path`` hits, and the Models tab came up pre-filled with the real
    ``<game>/FF9CustomMap``)."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    with pytest.raises(config.ConfigError):
        config.find_game_path()
    assert jobs.detect_game_mod() is None
    assert win.models_doc.mdl_mod.text() == "", "the Models tab was filled from a real install"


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


# ============================================ B2: a job button on a spec file the tab is not showing ===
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


def test_a_clean_run_on_another_owned_spec_runs_the_rows_shown(sdoc, tmp_path):
    """Review: the skip trusted EVERY file this session owned, not the one the rows came from. Open X
    (hue 25), Open Z (hue 60) -- clean rows, both owned -- retype X, Deploy: it ran X as it stood, a
    hue-25 spec, while the tab showed hue 60."""
    sdoc.select(RAMUH)
    specs = tmp_path / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    x, z = specs / "x_reskin.toml", specs / "z_reskin.toml"
    x.write_text(_hand_spec(sdoc.loaded(), 25.0), encoding="utf-8")
    z.write_text(_hand_spec(sdoc.loaded(), 60.0), encoding="utf-8")
    assert sdoc.open_spec(str(x)) and sdoc.open_spec(str(z))
    shown = _keys(sdoc.model().rows)
    assert not sdoc.model().dirty and _file_keys(sdoc, x) != shown
    _retype(sdoc, x)
    assert sdoc.run_action("deploy")
    argv, _kw = sdoc.t_run.jobs[-1]
    assert argv[4:6] == ["deploy", str(x)]
    assert _file_keys(sdoc, x) == shown, "the job ran a spec whose rows are not the ones on screen"


def test_a_clean_run_after_save_as_runs_the_rows_shown(sdoc, tmp_path):
    """The second route the review found: Open X, recolour, Save as Y (clean now, X and Y owned), retype
    X, Deploy -- it ran the un-recoloured X."""
    sdoc.select(RAMUH)
    specs = tmp_path / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    x, y = specs / "x_reskin.toml", specs / "y_reskin.toml"
    x.write_text(_hand_spec(sdoc.loaded(), 25.0), encoding="utf-8")
    assert sdoc.open_spec(str(x))
    _recolour(sdoc, 77.0)
    sdoc._ask_save_path = lambda suggested: str(y)
    assert sdoc.save_spec(ask=True) == str(y)
    shown = _keys(sdoc.model().rows)
    assert not sdoc.model().dirty and _file_keys(sdoc, x) != shown
    _retype(sdoc, x)
    assert sdoc.run_action("plan")
    assert sdoc.t_run.jobs[-1][0][4:6] == ["plan", str(x)]
    assert _file_keys(sdoc, x) == shown
    sdoc.t_run.finish(0)
    # ...and a clean run on the file the rows ARE is not rewritten
    stamp = x.stat().st_mtime_ns, x.read_bytes()
    assert sdoc.run_action("plan")
    assert sdoc.t_run.jobs[-1][0][4:6] == ["plan", str(x)]
    assert (x.stat().st_mtime_ns, x.read_bytes()) == stamp


def test_a_failed_save_as_does_not_make_a_foreign_spec_the_tabs(sdoc, tmp_path, monkeypatch):
    """Review: Save as added the dialog's path to the session's own files BEFORE writing. When the write
    then failed (read-only, locked), a spec from another session counted as the tab's, and a clean run
    on that path ran it -- or a later Save replaced it with no refusal."""
    sdoc.select(RAMUH)
    specs = tmp_path / "specs"
    specs.mkdir(parents=True, exist_ok=True)
    foreign = specs / "foreign_reskin.toml"
    foreign.write_text(_hand_spec(sdoc.loaded(), 25.0), encoding="utf-8")
    before = foreign.read_bytes()
    sdoc._ask_save_path = lambda suggested: str(foreign)

    def _locked(path, text):
        raise PermissionError(13, "Access is denied", str(path))

    with monkeypatch.context() as mp:
        mp.setattr(summonscan, "save_spec", _locked)
        assert sdoc.save_spec(ask=True) == ""
    assert "could not be written" in sdoc.spec_status.text()
    assert not summonscan.owns(str(foreign), sdoc.model().own), "a failed write made the file the tab's"
    # the write would land now (the lock is gone): a clean run on that path is still refused, not run
    _retype(sdoc, foreign)
    assert not sdoc.model().dirty
    assert not sdoc.run_action("plan")
    assert sdoc.t_run.jobs == []
    assert "already exists" in sdoc.spec_status.text()
    assert foreign.read_bytes() == before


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
    d._ask_unstamped_target = lambda *a: pytest.fail("no question was owed here")
    mod = tmp_path / "MOD"
    mod.mkdir()
    d.mdl_mod.setText(str(mod))
    yield d
    d.close()                                           # qt_drain parks it


_A, _B = [m.name for m in catalog.models(None, group="MAIN") if m.field][:2]


def _glb(tmp_path, stamp=None, name=None):
    p = tmp_path / ("%s.glb" % (name or stamp or "foreign"))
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
    mdoc._ask_unstamped_target = lambda glb, selected: True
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


def test_a_stampless_import_names_its_target_before_deploying(mdoc, tmp_path):
    """Review (residual of B3): a plain Blender export carries no stamp, so --like <selection> went out
    with no word -- export A, browse to B, import A.glb still deployed A's mesh over B silently. The
    target is now said once per (file, model) pair, so that exact sequence asks."""
    mod = mdoc.mdl_mod.text()
    bare = _glb(tmp_path, name="edited")
    asked, answer = [], [False]
    mdoc._ask_unstamped_target = lambda glb, selected: asked.append((glb, selected)) or answer[0]
    _select(mdoc, _A)
    assert _import(mdoc, bare) is None, "Cancel deploys nothing"
    assert asked == [(bare.name, _A)], "the question names the file and the model it lands on"
    answer[0] = True
    assert _import(mdoc, bare) == ["model-import", str(bare), "--like", _A, "--deploy", mod]
    assert _import(mdoc, bare) == ["model-import", str(bare), "--like", _A, "--deploy", mod]
    assert len(asked) == 2, "the same file over the same model is asked once (re-imports while editing)"
    _select(mdoc, _B)                                   # browsed away: the same file now lands on B
    assert _import(mdoc, bare) == ["model-import", str(bare), "--like", _B, "--deploy", mod]
    assert asked[-1] == (bare.name, _B) and len(asked) == 3


def _mint_line(mod, mid, name="MINTED"):
    (mod / "DictionaryPatch.txt").write_text(f"3DModel {mid} {name}\n", encoding="utf-8")


def test_onto_id_puts_the_edit_on_a_minted_id(mdoc, tmp_path):
    """Tutorial 10's gap: the tab could MINT an id but never put the EDITED mesh on it (model-import --id
    was CLI-only). Blank still overrides the original; a minted id goes out as --id."""
    from pathlib import Path
    mod = Path(mdoc.mdl_mod.text())
    _mint_line(mod, 6000)
    _select(mdoc, _B)
    stamped = _glb(tmp_path, _B)
    assert _import(mdoc, stamped) == ["model-import", str(stamped), "--deploy", str(mod)], "blank = override"
    mdoc.mdl_import_id.setText("6000")
    assert _import(mdoc, stamped) == ["model-import", str(stamped), "--id", "6000", "--deploy", str(mod)]


@pytest.mark.parametrize("typed", ["6001", "12", "abc"])
def test_onto_id_refuses_an_id_the_game_would_never_load(mdoc, tmp_path, typed):
    """An unminted id writes mesh files no 3DModel line registers (the game never loads them); below 6000
    is another REAL model. Both are said, and nothing runs."""
    from pathlib import Path
    _mint_line(Path(mdoc.mdl_mod.text()), 6000)
    warned = []
    mdoc._warn = lambda title, text: warned.append(title)
    _select(mdoc, _B)
    mdoc.mdl_import_id.setText(typed)
    assert _import(mdoc, _glb(tmp_path, _B)) is None
    assert warned == (["Not minted yet"] if typed == "6001" else ["Bad id"])


def test_the_onto_id_message_says_clips_are_left_out(mdoc, monkeypatch, tmp_path):
    """The import leaves changed clips out on a minted id (they are the original's). The tab must say so."""
    said = []
    monkeypatch.setattr(mdoc, "_run", lambda argv, **kw: said.append(kw["ok_next"]) or True)
    mod = tmp_path / "MOD"
    (mod / "DictionaryPatch.txt").write_text("3DModel 6000 GEO_MAIN_F1_VIV\n", encoding="utf-8")
    mdoc.mdl_glb.setText(str(_glb(tmp_path, stamp=_A)))
    mdoc.mdl_import_id.setText("6000")
    mdoc.on_model_import()
    assert len(said) == 1 and "any clip you changed was left out" in said[0]
    assert "animation changes are left out" in mdoc.mdl_import_id.toolTip()


def test_a_finished_mint_aims_onto_id_at_the_new_model(mdoc, monkeypatch):
    """The second half of the "new model from my edit" loop is importing onto the id just minted."""
    done = []
    monkeypatch.setattr(mdoc, "_run", lambda argv, **kw: done.append(kw["on_finished"]) or True)
    _select(mdoc, _B)
    mdoc.mdl_mint_id.setText("6007")
    mdoc.on_model_mint()
    assert mdoc.mdl_import_id.text() == "", "not before the mint succeeds"
    done[0](1)
    assert mdoc.mdl_import_id.text() == "", "a failed mint aims nothing"
    done[0](0)
    assert mdoc.mdl_import_id.text() == "6007"


def test_the_import_questions_default_to_their_likely_answer(mdoc, monkeypatch):
    """The seams' own dialogs: Enter (the default button) answers with the .glb's stamp, and imports a
    stampless file over the selection."""
    del mdoc._ask_import_target                         # the real seams, Enter answered by the default
    del mdoc._ask_unstamped_target
    monkeypatch.setattr(modelsdoc, "QMessageBox", _EnterBox)
    assert mdoc._ask_import_target("A.glb", _A, _B) == _A
    assert mdoc._ask_unstamped_target("edited.glb", _B) is True

"""Tk form-editor fences, batch 6 (GUI audit): ``ff9mapkit edit`` (editor/app.py).

  E1  closing the window, New, or Open (another file or the SAME one again) asks before dropping unsaved
      edits (it used to discard them silently) -- and never traps the window: a value from the file the
      form cannot read back rides along untouched, a typed bad value can be dropped on close, a step or
      option typed but never applied is asked about, and a job still writing is asked about; a save over a
      file that changed on disk (the "cannot show" page's hand fix) asks before it writes;
  E2  "Build to game" installs into the PINNED mod folder, snapshots it first, keeps the folder's other
      registrations, refuses before writing a byte, names the undo before the build writes, says which
      mod-wide files the install rewrites, and names the undo again when the build stops partway; in the
      install job's own words, it says it waits on another deploy's folder lock, names the cause of a
      refused backup, counts the backups it keeps, and says when the folder does not exist yet;
  E3  Build & Test labels, deploys (--id) and reverts ONE slot -- the checkout's pinned id, else 4003 --
      and Revert resolves that slot's own script at click time, never the generic latest one; the undo
      home is the MAIN repo even when the editor runs from a worktree, and a bare launch finds its checkout;
  E4  a parse error keeps the tree on the row the form is still editing (selection AND focus), without
      re-entering the commit.

Nothing here touches the developer's machine: the dev checkout is a scratch tree (ctor seam ``repo=``), the
game install is a scratch folder (ctor seam ``game_mod_fn=`` or a patched ``config.find_game_path``), every
prompt is answered through an instance seam or a stub, the app's ``subprocess`` NAME is swapped for a stub
that refuses (the real module stays whole, so git still answers jobs.main_repo_root), and the deploy env vars
are cleared. A test needing a Tk root skips cleanly where Tk cannot open one.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

import _tkinter                                       # noqa: E402

from ff9mapkit import build, config                   # noqa: E402
from ff9mapkit.editor import app, jobs                # noqa: E402

_REPO = Path(__file__).resolve().parents[2]           # this checkout (tools/repo_root.py, tools/deploy_field.py)

_TOML = ('[field]\nid = 30999\nname = "X"\narea = 11\n\n'
         '[[npc]]\nname = "Vivi"\npreset = "vivi"\ndialogue = "hi"\n')
# a value the FORM cannot read back: a word that is no place an exit can lead to
_UNREADABLE = _TOML + '\n[[gateway]]\nname = "exit"\nto = "the docks"\n'
_CUTSCENE = _TOML + '\n[cutscene]\nsteps = [{ say = "one" }]\n'
_CHOICE = _TOML + '\n[[choice]]\nnpc = "Vivi"\nprompt = "Well?"\n\n[[choice.options]]\ntext = "Yes"\n'


# ------------------------------------------------------------------ the clean room
@pytest.fixture(autouse=True)
def _clean_room(monkeypatch):
    """No real modal, no real subprocess, no deploy env var leaking in from the developer's shell."""
    for var in ("FF9_MOD_FOLDER", "FF9_REPO", "FF9_GAME_PATH"):
        monkeypatch.delenv(var, raising=False)
    errors = []
    monkeypatch.setattr(app.messagebox, "showerror", lambda *a, **k: errors.append(a))
    monkeypatch.setattr(app.messagebox, "showinfo", lambda *a, **k: None)
    monkeypatch.setattr(app.messagebox, "askyesno", lambda *a, **k: False)
    monkeypatch.setattr(app.messagebox, "askyesnocancel", lambda *a, **k: None)

    def _no_subprocess(*a, **k):
        raise AssertionError(f"a test reached a real subprocess: {a}")
    # swap the app's NAME, never the shared module's attributes: patching subprocess.run itself is process-wide,
    # and it made tools/repo_root.py's git call fail, so main_repo_root fell back to the checkout it was asked
    # about and a fence could not tell the MAIN repo from a worktree (project-ff9-global-module-monkeypatch)
    monkeypatch.setattr(app, "subprocess", types.SimpleNamespace(run=_no_subprocess, Popen=_no_subprocess))
    return errors


def _scratch_repo(tmp_path, pin=None):
    """A dev checkout with the deploy scripts (a dummy tools/deploy_field.py), bounded by its own .git so the
    deploy-pin walk can never climb out to a real checkout."""
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "tools").mkdir()
    (repo / "tools" / "deploy_field.py").write_text("raise SystemExit('never run')\n", encoding="utf-8")
    if pin is not None:
        (repo / ".ff9deploy.toml").write_text(pin, encoding="utf-8")
    return repo


@pytest.fixture(scope="module")
def _tk():
    """ONE Tk interpreter per module: creating a Tk() per test trips CPython-on-Windows' intermittent
    "Can't find a usable init.tcl", which would turn a fence into a silent skip. Retried for the same reason."""
    err = None
    for _ in range(3):
        try:
            r = tk.Tk()
            break
        except tk.TclError as e:                      # a headless box -- nothing to mount on
            err = e
    else:
        pytest.skip(f"no Tk display: {err}")
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture
def root(_tk):
    """A fresh toplevel per test -- the editor's own window (EditorApp mounts on it and wires its close)."""
    top = tk.Toplevel(_tk)
    top.withdraw()
    yield top
    try:
        tk.Toplevel.destroy(top)                      # the class method: a test may stub the instance's
    except tk.TclError:
        pass


def _pump(r, n=200):
    """Process queued Tk events, BOUNDED: a select handler that re-queues its own event (the re-entrancy
    bug) would make root.update() spin forever instead of failing the assertion."""
    for _ in range(n):
        if not r.tk.dooneevent(_tkinter.ALL_EVENTS | _tkinter.DONT_WAIT):
            break


def _editor(root, tmp_path, *, pin=None, game_mod_fn=lambda: None, toml=_TOML, repo=None, **kw):
    repo = repo or _scratch_repo(tmp_path, pin)
    f = tmp_path / "X.field.toml"
    f.write_text(toml, encoding="utf-8")
    ed = app.EditorApp(root, f, repo=repo, game_mod_fn=game_mod_fn, **kw)
    _pump(root)                                       # the load's reselect mounts the Field form
    assert ed._active_iid() == "field"
    return ed


def _select(ed, root, iid):
    ed.tree.selection_set(iid)                        # what a click on the row does
    _pump(root)


def _var(ed, key):
    return ed.getters[key].__self__                   # the form's tk Variable behind a getter


def _log_text(ed):
    return ed.status.get("1.0", "end")


def _wait_idle(ed, timeout=20.0):
    end = time.monotonic() + timeout
    while ed.busy and time.monotonic() < end:
        time.sleep(0.01)
    assert not ed.busy, "the worker never finished"


# ================================================================== E1: closing / New ask first
def _close(root):
    cmd = root.protocol("WM_DELETE_WINDOW")
    assert cmd, "the window's close button has no handler -- it would drop unsaved edits"
    root.tk.call(cmd)


def test_closing_with_an_edit_asks_and_cancel_keeps_the_window(root, tmp_path):
    ed = _editor(root, tmp_path)
    _var(ed, "title").set("A new title")             # still only in the form: the gate must commit it
    asked, destroyed = [], []
    ed._ask_yes_no_cancel = lambda title, msg: asked.append(msg) or None
    root.destroy = lambda: destroyed.append(True)
    _close(root)
    assert len(asked) == 1 and "before closing" in asked[0] and "X.field.toml" in asked[0]
    assert not destroyed, "Cancel must keep the window open"
    assert ed.doc.data["field"]["title"] == "A new title", "the open form's edit was folded in, not lost"


def test_closing_yes_saves_then_closes_and_no_discards(root, tmp_path):
    ed = _editor(root, tmp_path)
    _var(ed, "title").set("Saved title")
    destroyed = []
    root.destroy = lambda: destroyed.append(True)
    ed._ask_yes_no_cancel = lambda title, msg: True
    _close(root)
    assert destroyed == [True]
    assert 'title = "Saved title"' in ed.doc.path.read_text(encoding="utf-8")

    _var(ed, "title").set("Thrown away")
    ed._ask_yes_no_cancel = lambda title, msg: False
    _close(root)
    assert destroyed == [True, True]
    assert "Thrown away" not in ed.doc.path.read_text(encoding="utf-8"), "No must not save"


def test_closing_an_unchanged_field_does_not_ask(root, tmp_path):
    ed = _editor(root, tmp_path)
    destroyed = []
    root.destroy = lambda: destroyed.append(True)
    ed._ask_yes_no_cancel = lambda title, msg: pytest.fail("nothing changed -- no prompt")
    _close(root)
    assert destroyed == [True]


def test_closing_with_a_typed_bad_value_asks_to_drop_it(root, tmp_path, _clean_room):
    """A typed value that does not parse used to keep the window open with no way to discard: every press of
    X showed an error and returned. Closing now asks -- drop this form's edits and close, or go back -- and
    the rest of the doc's unsaved edits are still offered for saving."""
    ed = _editor(root, tmp_path)
    _select(ed, root, "npc:0")
    _var(ed, "dialogue").set("an edited line")       # a change on another row, folded by moving off it
    _select(ed, root, "field")
    _var(ed, "id").set("abc")
    asked, saves, destroyed = [], [], []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or False
    ed._ask_yes_no_cancel = lambda title, msg: saves.append(msg) or False
    root.destroy = lambda: destroyed.append(True)
    _close(root)
    assert len(asked) == 1 and "can't be read" in asked[0] and "whole number" in asked[0]
    assert not destroyed and not saves, "No goes back to fix the value"
    assert _var(ed, "id").get() == "abc", "going back keeps what was typed"

    ed._ask_yes_no = lambda title, msg: True
    _close(root)
    assert destroyed == [True], "a bad value can never trap the window open"
    assert len(saves) == 1, "the other row's unsaved edit is still offered for saving"
    assert ed.doc.data["field"]["id"] == 30999 and _var(ed, "id").get() == "30999", "the form's edit was dropped"
    assert not _clean_room, "the close question carries the message -- no error box on top of it"


def test_new_with_a_typed_bad_value_stays_and_says_why(root, tmp_path, monkeypatch, _clean_room):
    ed = _editor(root, tmp_path)
    _var(ed, "id").set("abc")
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **k: str(tmp_path / "Y.field.toml"))
    ed.on_new()
    assert ed.doc.path.name == "X.field.toml" and len(_clean_room) == 1


def test_a_file_value_the_form_cannot_read_back_never_traps_the_row_or_the_window(root, tmp_path, _clean_room):
    """A gateway's to = "the docks" is a value its form cannot read back. Re-parsing it on every fold made it an
    error on every row switch, Save, New and close: the window could not be closed, and the only ways out changed
    the exit. (It was the world-map exit, to = "worldmap", which the box takes by now.)"""
    ed = _editor(root, tmp_path, toml=_UNREADABLE)
    _select(ed, root, "gateway:0")
    assert ed._active_iid() == "gateway:0"
    _select(ed, root, "field")
    assert ed._active_iid() == "field" and not _clean_room, "moving off an untouched row is not an error"
    _select(ed, root, "gateway:0")
    destroyed = []
    root.destroy = lambda: destroyed.append(True)
    ed._ask_yes_no_cancel = lambda title, msg: pytest.fail("nothing was edited -- no prompt")
    _close(root)
    assert destroyed == [True] and not _clean_room
    assert ed.doc.data["gateway"][0]["to"] == "the docks"


@pytest.mark.parametrize("word", ["hub", "end", "worldmap"])
def test_an_exit_takes_the_words_for_a_place_without_a_field_id(root, tmp_path, _clean_room, word):
    ed = _editor(root, tmp_path, toml=_TOML + '\n[[gateway]]\nname = "exit"\nto = "worldmap"\n')
    _select(ed, root, "gateway:0")
    assert _var(ed, "to").get() == "worldmap"
    boxes = [root]
    for w in boxes:                                       # breadth-first: the list grows as it is read
        boxes += w.winfo_children()
    offered = [w for w in boxes if w.winfo_class() == "TCombobox" and word in w.cget("values")]
    assert len(offered) == 1 and str(offered[0].cget("state")) != "readonly", "a list to pick from, and a box to type in"
    _var(ed, "to").set(word)
    _var(ed, "name").set("way out")
    assert ed.on_save() is True and not _clean_room
    text = ed.doc.path.read_text(encoding="utf-8")
    assert f'to = "{word}"' in text and 'name = "way out"' in text


def test_editing_another_key_keeps_the_value_the_form_cannot_read(root, tmp_path, _clean_room):
    ed = _editor(root, tmp_path, toml=_UNREADABLE)
    _select(ed, root, "gateway:0")
    _var(ed, "name").set("world exit")
    assert ed.on_save() is True and not _clean_room
    text = ed.doc.path.read_text(encoding="utf-8")
    assert 'to = "the docks"' in text and 'name = "world exit"' in text


def test_new_asks_before_replacing_an_edited_field(root, tmp_path, monkeypatch):
    ed = _editor(root, tmp_path)
    _var(ed, "title").set("Mine")
    new = tmp_path / "Y.field.toml"
    monkeypatch.setattr(app.filedialog, "asksaveasfilename", lambda **k: str(new))
    asked = []
    ed._ask_yes_no_cancel = lambda title, msg: asked.append(msg) or None
    ed.on_new()
    assert len(asked) == 1 and "before creating Y.field.toml" in asked[0]
    assert ed.doc.path.name == "X.field.toml" and ed.doc.data["field"]["title"] == "Mine", \
        "Cancel must keep the edited field open"

    ed._ask_yes_no_cancel = lambda title, msg: False       # discard -> the new field replaces it
    ed.on_new()
    assert ed.doc.path == new


def test_reopening_the_open_file_asks_before_reloading_it(root, tmp_path, monkeypatch):
    """Open on the file already open read it again from disk and dropped every unsaved edit without a word:
    the save gate only ran when the path was a DIFFERENT file."""
    ed = _editor(root, tmp_path)
    _var(ed, "title").set("Mine")
    monkeypatch.setattr(app.filedialog, "askopenfilename", lambda **k: str(ed.doc.path))
    asked = []
    ed._ask_yes_no_cancel = lambda title, msg: asked.append(msg) or None
    ed.on_open()
    assert len(asked) == 1 and "before reloading it from disk" in asked[0]
    assert ed.doc.data["field"]["title"] == "Mine", "Cancel keeps the edit"

    ed._ask_yes_no_cancel = lambda title, msg: False       # Don't save -> the file is read again
    ed.on_open()
    _pump(root)
    assert "title" not in ed.doc.data["field"]


def test_reopening_an_unchanged_file_reloads_without_asking(root, tmp_path, monkeypatch):
    ed = _editor(root, tmp_path)
    monkeypatch.setattr(app.filedialog, "askopenfilename", lambda **k: str(ed.doc.path))
    ed._ask_yes_no_cancel = lambda title, msg: pytest.fail("nothing changed -- no prompt")
    ed.doc.path.write_text(_TOML.replace("area = 11", "area = 12"), encoding="utf-8")
    ed.on_open()
    assert ed.doc.data["field"]["area"] == 12


def _on_cutscene(ed, root):
    _select(ed, root, "cutscene")
    assert ed._active_iid() == "cutscene" and ed.step_widgets is not None


def test_closing_with_a_typed_but_unadded_step_asks(root, tmp_path):
    """The step editor is not the form, so folding the form never saved it: a typed step was dropped on close."""
    ed = _editor(root, tmp_path, toml=_CUTSCENE)
    _on_cutscene(ed, root)
    ed.step_widgets["val"].set("a line never added")
    asked, destroyed = [], []
    ed._ask_yes_no = lambda title, msg: asked.append((title, msg)) or False
    root.destroy = lambda: destroyed.append(True)
    _close(root)
    assert not destroyed
    assert asked and asked[0][0] == "Unapplied edit" and "never added" in asked[0][1] \
        and "a line never added" in asked[0][1] and "Add step" in asked[0][1]
    ed._ask_yes_no = lambda title, msg: True
    _close(root)
    assert destroyed == [True]


def test_a_selected_step_changed_but_not_updated_asks(root, tmp_path):
    ed = _editor(root, tmp_path, toml=_CUTSCENE)
    _on_cutscene(ed, root)
    ed.step_widgets["listbox"].selection_set(0)
    ed._step_selected(None)                           # what a click on the step row does
    assert ed._unapplied_subedit() is None, "a step loaded and left alone is not an edit"
    ed.step_widgets["val"].set("two")
    asked = []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or False
    root.destroy = lambda: pytest.fail("No must keep the window open")
    _close(root)
    assert asked and "step 0" in asked[0] and "Update selected" in asked[0]


def test_an_added_or_removed_step_is_not_asked_about(root, tmp_path):
    ed = _editor(root, tmp_path, toml=_CUTSCENE)
    _on_cutscene(ed, root)
    ed.step_widgets["val"].set("two")
    ed._step_add()
    assert ed._unapplied_subedit() is None, "an added step is in the doc"
    ed.step_widgets["listbox"].selection_clear(0, "end")
    ed.step_widgets["listbox"].selection_set(0)
    ed._step_selected(None)
    ed._step_remove()
    assert ed._unapplied_subedit() is None, "a removed step's text is not a step waiting to be added"
    destroyed = []
    root.destroy = lambda: destroyed.append(True)
    ed._ask_yes_no = lambda title, msg: pytest.fail("nothing is waiting in the step editor")
    ed._ask_yes_no_cancel = lambda title, msg: False      # the doc did change: discard it
    _close(root)
    assert destroyed == [True]


def test_closing_with_a_typed_but_unadded_option_asks(root, tmp_path):
    ed = _editor(root, tmp_path, toml=_CHOICE)
    _select(ed, root, "choice:0")
    assert ed.opt_widgets is not None
    assert ed._unapplied_subedit() is None, "a blank option editor is not an edit"
    ed.opt_widgets["vars"]["text"].set("Maybe")
    asked = []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or False
    root.destroy = lambda: pytest.fail("No must keep the window open")
    _close(root)
    assert asked and "never added" in asked[0] and "Maybe" in asked[0] and "Add new" in asked[0]

    ed.opt_widgets["listbox"].selection_set(0)
    ed._opt_load(None)
    ed._opt_remove()
    assert ed._unapplied_subedit() is None, "a removed option's text is not an option waiting to be added"


def test_closing_while_an_install_writes_asks_first(root, tmp_path, monkeypatch):
    """The worker is a daemon thread: closing the window ended the process mid-build_mod into the LIVE folder,
    and the log line naming the undo went with it. Driven through the button and the REAL _run."""
    live = _live_folder(tmp_path / "game")
    started, release = threading.Event(), threading.Event()

    def _slow(out):
        started.set()
        release.wait(20)
    _fake_build(monkeypatch, on_build=_slow)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    ed.post = lambda m: None
    ed._ask_yes_no = lambda title, msg: True              # the install's own confirm
    ed.on_build_game()
    try:
        assert started.wait(20), "the install never reached the build"
        asked, destroyed = [], []
        ed._ask_yes_no = lambda title, msg: asked.append((title, msg)) or False
        root.destroy = lambda: destroyed.append(True)
        _close(root)
        assert not destroyed
        assert asked and asked[0][0] == "Still working" and str(live) in asked[0][1] \
            and "half-written" in asked[0][1]
        ed._ask_yes_no = lambda title, msg: True
        _close(root)
        assert destroyed == [True]
    finally:
        release.set()
        _wait_idle(ed)
    assert ed._job_note is None, "a finished job leaves nothing to ask about"


def test_closing_while_a_read_only_job_runs_does_not_ask(root, tmp_path):
    ed = _editor(root, tmp_path)
    release = threading.Event()
    ed._run(lambda: release.wait(20))                 # Check's shape: no note -- it writes nothing
    try:
        destroyed = []
        root.destroy = lambda: destroyed.append(True)
        ed._ask_yes_no = lambda title, msg: pytest.fail(f"a read-only job is not asked about: {msg}")
        _close(root)
        assert destroyed == [True]
    finally:
        release.set()
        _wait_idle(ed)


# ================================================================== E2: Build to game
def _fake_build(monkeypatch, *, probs=(), on_build=None):
    """Stand in for the real build (no templates, no game): record the build_mod call."""
    calls = []
    proj = type("P", (), {"id": 30999})()
    monkeypatch.setattr(build.FieldProject, "load", classmethod(lambda cls, *a, **k: proj))
    monkeypatch.setattr(build, "validate", lambda p: list(probs))

    def _bm(projects, out, **kw):
        calls.append({"out": Path(out), **kw})
        if on_build:
            on_build(Path(out))
        return {"dictionary": ["FieldScene 30999 11 30999 X 30999"], "warnings": []}
    monkeypatch.setattr(build, "build_mod", _bm)
    return calls


def _live_folder(game, name="FF9CustomMap-lane"):
    live = game / name
    live.mkdir(parents=True)
    (live / "DictionaryPatch.txt").write_text("FieldScene 4005 11 4005 OTHER 4005\n", encoding="utf-8")
    return live


def test_build_to_game_targets_the_pinned_folder(root, tmp_path, monkeypatch):
    """The resolver the Workspace uses (jobs.detect_game_mod): $FF9_MOD_FOLDER > the pin > FF9CustomMap --
    it used to hard-code FF9CustomMap, so a pinned checkout installed into the shared folder."""
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setattr(config, "find_game_path", lambda *a, **k: game)   # never the real install
    ed = _editor(root, tmp_path, pin='mod_folder = "FF9CustomMap-lane"\n', game_mod_fn=None)
    asked, runs = [], []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or True
    ed._run = lambda fn, *a, **k: runs.append((fn.__name__, a))
    target = game / "FF9CustomMap-lane"
    target.mkdir()                                    # there to back up (a missing one is its own fence)
    ed.on_build_game()
    assert runs == [("_build", (str(target), True))]
    assert str(target) in asked[0] and "backed up first" in asked[0]


def test_install_snapshots_first_then_keeps_the_folders_other_fields(root, tmp_path, monkeypatch):
    live = _live_folder(tmp_path / "game")
    seen = {}

    def _at_build(out):                                   # what exists the moment the first byte is written
        backups = ed.repo / "backups"
        seen["backup"] = [p.read_text(encoding="utf-8") for p in backups.rglob("DictionaryPatch.txt")]
        seen["log"] = list(msgs)
    calls = _fake_build(monkeypatch, on_build=_at_build)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    assert len(calls) == 1
    assert calls[0]["out"] == live and calls[0]["preserve_existing"] is True, \
        "a populated folder must be installed INTO, not refused after this field's files were written"
    assert calls[0]["mod_name"] == "FF9CustomMap-lane", "the folder's own name, as deploy_field does"
    assert seen["backup"] == ["FieldScene 4005 11 4005 OTHER 4005\n"], "the snapshot lands BEFORE the build"
    reverts = list((ed.repo / "tools" / "scroll_out").glob("revert_install*.py"))
    assert reverts and any(str(r) in m for r in reverts for m in msgs), "the log names the undo script"
    assert any(str(r) in m for r in reverts for m in seen["log"]), \
        "the undo is named BEFORE the build starts writing, not only after it succeeds"


def test_an_install_switches_its_folder_on_in_the_games_mod_list(root, tmp_path, monkeypatch):
    """A pinned folder that the game does not load yet: the install was there and did not show."""
    live = _live_folder(tmp_path / "game")
    ini = live.parent / "Memoria.ini"
    was = '[Mod]\nFolderNames = "MoguriMain"\nPriorities = "MoguriMain"\n'
    ini.write_text(was, encoding="utf-8")
    _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    assert ini.read_text(encoding="utf-8") == was.replace('"MoguriMain"', '"FF9CustomMap-lane", "MoguriMain"')
    assert any("FF9CustomMap-lane is at the top of the game's mod list now" in m for m in msgs), msgs
    assert "To undo this install, run" in msgs[-1], msgs
    script = _the_install_revert(ed.repo / "tools" / "scroll_out")
    subprocess.run([sys.executable, str(script)], check=True, capture_output=True)
    assert ini.read_text(encoding="utf-8") == was


def _the_install_revert(scroll_out):
    """The ONE undo an install armed. Every snapshot gets its own ``revert_install_<tag>.py`` (the install
    lane's per-snapshot revert, jobs.install_snapshot); the old shared ``revert_install.py`` is never written."""
    found = sorted(Path(scroll_out).glob(f"{jobs.INSTALL_REVERT_PREFIX}*.py"))
    assert len(found) == 1, f"one install, one undo script: {found}"
    assert not (Path(scroll_out) / "revert_install.py").exists(), "the shared legacy name is never written"
    return found[0]


def test_an_install_that_stops_partway_names_the_undo(root, tmp_path, monkeypatch):
    """A BuildError past the first write (no C# compiler for a scripted field) left only a traceback under a
    half-written live folder: the undo line came after build_mod returned, so it never came."""
    live = _live_folder(tmp_path / "game")

    def _half(out):
        (out / "DictionaryPatch.txt").write_text("HALF WRITTEN\n", encoding="utf-8")
        raise build.BuildError("no C# compiler was found")
    _fake_build(monkeypatch, on_build=_half)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    revert = _the_install_revert(ed.repo / "tools" / "scroll_out")
    err = [m for m in msgs if m.startswith("ERROR")]
    assert err and "no C# compiler was found" in err[0] and "Traceback" not in err[0]
    after = msgs[msgs.index(err[0]):]
    assert any(str(revert) in m and "put the folder back" in m for m in after), \
        "the failure says how to undo the half-written folder"


def test_build_to_game_drives_the_snapshot_through_its_own_click(root, tmp_path, monkeypatch):
    """The call-site fence: the button itself, not just _build, spends the snapshot + preserve."""
    live = _live_folder(tmp_path / "game")
    calls = _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    ed._ask_yes_no = lambda title, msg: True
    ed._run = lambda fn, *a, **k: fn(*a)
    ed.post = lambda m: None
    ed.on_build_game()
    assert calls and calls[0]["out"] == live and calls[0]["preserve_existing"] is True
    assert list((ed.repo / "backups").rglob("DictionaryPatch.txt")), "no snapshot was taken"


def test_the_install_confirm_names_the_mod_wide_files_it_rewrites(root, tmp_path):
    """'Other fields in the folder stay registered' is true, but build_mod still writes the mod-wide files
    from this one field: a field with no scripts REMOVES the folder's Scripts tree (other fields' formula
    DLL). The confirm names what is there instead of implying it all comes through untouched."""
    live = _live_folder(tmp_path / "game")
    (live / "StreamingAssets" / "Scripts").mkdir(parents=True)
    (live / "BattlePatch.txt").write_text("Battle: 1\nMusic: 2\n", encoding="utf-8")
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    asked = []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or False
    ed.on_build_game()
    assert "stay registered" in asked[0]
    assert "StreamingAssets/Scripts" in asked[0] and "removed if this field has none" in asked[0]
    assert "BattlePatch.txt" in asked[0] and "TextPatch.txt" not in asked[0], "only what is there is named"


def test_a_folder_with_no_mod_wide_files_gets_no_warning(tmp_path):
    live = _live_folder(tmp_path / "game")
    assert app.shared_files_note(live) == ""
    (live / "TextPatch.txt").write_text(">DATABASE\n", encoding="utf-8")
    (live / "StreamingAssets" / "Data").mkdir(parents=True)
    note = app.shared_files_note(live)
    assert "TextPatch.txt and the game-data tables" in note and "Scripts" not in note


def test_an_invalid_field_is_refused_before_anything_is_written(root, tmp_path, monkeypatch):
    live = _live_folder(tmp_path / "game")
    calls = _fake_build(monkeypatch, probs=["[field] id is missing"])
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    assert not calls
    assert not (ed.repo / "backups").exists(), "a refused build takes no snapshot either"
    assert any(m.startswith("INVALID") for m in msgs)


def test_a_backup_that_cannot_be_written_refuses_the_install(root, tmp_path, monkeypatch):
    """...and says WHY, in the install job's own words: a file it may not write is not a full disk, and
    neither is another deploy holding the folder (each has its own fix)."""
    live = _live_folder(tmp_path / "game")
    calls = _fake_build(monkeypatch)

    def _denied(*a, **k):
        raise PermissionError(13, "Access is denied", str(live / "DictionaryPatch.txt"))
    monkeypatch.setattr(jobs, "install_snapshot", _denied)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    assert not calls, "an install that could not be undone must not run"
    err = [m for m in msgs if m.startswith("ERROR: refused")]
    assert len(err) == 1 and "permission denied" in err[0] and "nothing was installed" in err[0], msgs
    assert "DictionaryPatch.txt" in err[0], "the refusal names the file it could not copy"


def test_an_install_under_another_deploys_lock_says_it_waits_and_names_the_lock(root, tmp_path, monkeypatch):
    """Another deploy or revert holds <folder>.ff9lock: the editor sat silent for up to FOLDER_LOCK_TIMEOUT
    (120 s), then said the backup 'could not be written' -- the wrong cause, and no fix. It says it is waiting
    as the wait starts, and a timeout names the lock and says to try again. Nothing is installed."""
    from ff9mapkit import fsutil
    live = _live_folder(tmp_path / "game")
    calls = _fake_build(monkeypatch)
    monkeypatch.setattr(fsutil, "FOLDER_LOCK_TIMEOUT", 0.5)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    with fsutil.locked_mod_folder(live, timeout=5):   # another deploy's hold on the same folder
        ed._build(str(live), True)
    assert not calls, "an install that could not be backed up must not run"
    waits = [i for i, m in enumerate(msgs) if "Waiting for another deploy or revert" in m]
    err = [i for i, m in enumerate(msgs) if m.startswith("ERROR: refused")]
    assert waits and err and waits[0] < err[0], f"no wait notice before the refusal: {msgs}"
    assert "locked" in msgs[err[0]] and "Try again" in msgs[err[0]], msgs[err[0]]
    assert "could not be written" not in msgs[err[0]], "a held lock was reported as a failed write"
    assert not list((ed.repo / "tools" / "scroll_out").glob("revert_install*.py")), "an undo armed for nothing"


def test_an_install_counts_the_backups_it_keeps(root, tmp_path, monkeypatch):
    """Every Build to game copies the whole folder, and the copies are never pruned (the owner's call): the
    install says how many it keeps for this folder, how big, and where -- as the Workspace's install job does."""
    live = _live_folder(tmp_path / "game")
    (live / "big.bin").write_bytes(b"\0" * 200_000)
    _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    for _ in range(2):
        ed._build(str(live), True)
    kept = [m for m in msgs if "Pre-install backups kept for FF9CustomMap-lane" in m]
    assert len(kept) == 2, msgs
    assert ": 2 (" in kept[-1] and str(ed.repo / "backups") in kept[-1], kept[-1]


def test_an_install_into_a_folder_that_does_not_exist_says_its_undo_removes_it(root, tmp_path, monkeypatch):
    """A pinned folder not made yet: nothing is copied, and the undo REMOVES the folder the install creates.
    The confirm and the log both said it was 'backed up first'."""
    game = tmp_path / "game"
    game.mkdir()
    new = game / "FF9CustomMap-new"
    _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: new)
    asked, msgs = [], []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or True
    ed._run = lambda fn, *a, **k: fn(*a)
    ed.post = msgs.append
    ed.on_build_game()
    assert "does not exist yet" in asked[0] and "backed up first" not in asked[0], asked[0]
    revert = _the_install_revert(ed.repo / "tools" / "scroll_out")
    assert not any("Backed up" in m for m in msgs), msgs
    assert any("does not exist yet" in m and "removes it again" in m and str(revert) in m for m in msgs), msgs


def test_no_install_found_builds_into_the_picked_folder_without_a_snapshot(root, tmp_path, monkeypatch):
    out = tmp_path / "staging"
    calls = _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: None)
    monkeypatch.setattr(app.filedialog, "askdirectory", lambda **k: str(out))
    asked = []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or True
    ed._run = lambda fn, *a, **k: fn(*a)
    ed.post = lambda m: None
    ed.on_build_game()
    assert calls and calls[0]["out"] == out and calls[0]["preserve_existing"] is True
    assert "not backed up" in asked[0]
    assert not (ed.repo / "backups").exists()


# ================================================================== E3: Build & Test + Revert
def test_build_and_test_label_and_deploy_name_the_same_pinned_slot(root, tmp_path):
    ed = _editor(root, tmp_path, pin="id = 30123\n")
    assert ed.btn_test.cget("text") == "Build & Test (30123)"
    runs = []
    ed._ask_yes_no = lambda title, msg: "30123" in msg
    ed._run = lambda fn, *a, **k: runs.append(a)
    ed.on_test()
    argv, tid = runs[0]
    assert tid == 30123
    assert argv[argv.index("--id") + 1] == "30123", "the deploy must land where the label says"
    assert Path(argv[1]) == ed.repo / "tools" / "deploy_field.py"


def test_build_and_test_without_a_pin_is_the_shared_4003(root, tmp_path):
    ed = _editor(root, tmp_path)
    assert ed.btn_test.cget("text") == "Build & Test (4003)"
    runs = []
    ed._ask_yes_no = lambda title, msg: True
    ed._run = lambda fn, *a, **k: runs.append(a)
    ed.on_test()
    argv, _tid = runs[0]
    assert argv[argv.index("--id") + 1] == "4003", "--id passed explicitly, never left to the tool"


def test_revert_runs_the_slots_own_script_resolved_at_click_time(root, tmp_path):
    ed = _editor(root, tmp_path, pin="id = 30123\n")
    scroll = ed.repo / "tools" / "scroll_out"
    scroll.mkdir(parents=True)
    (scroll / "revert_deploy.py").write_text("# the generic LATEST -- maybe another session's room\n")
    runs = []
    ed._run = lambda fn, *a, **k: runs.append(a)
    ed._ask_yes_no = lambda title, msg: pytest.fail("nothing of this slot's to revert -- no prompt")
    ed.on_revert()
    assert not runs, "the generic latest revert must never stand in for the slot's own"
    assert "Nothing to revert" in _log_text(ed) and "30123" in _log_text(ed)

    own = scroll / "revert_deploy_30123.py"                # deployed AFTER the editor opened
    own.write_text("# this slot's undo\n")
    ed._ask_yes_no = lambda title, msg: "30123" in msg
    ed.on_revert()
    argv, tid = runs[0]
    assert Path(argv[-1]) == own and tid == 30123


def test_an_installed_copy_shows_no_test_buttons(root, tmp_path):
    bare = tmp_path / "bare"
    (bare / ".git").mkdir(parents=True)
    f = tmp_path / "X.field.toml"
    f.write_text(_TOML, encoding="utf-8")
    ed = app.EditorApp(root, f, repo=bare, game_mod_fn=lambda: None)
    assert not ed.has_tools and not hasattr(ed, "btn_test") and not hasattr(ed, "btn_revert")


# ------------------------------------- the undo home is the MAIN repo, even launched from a worktree
def _git(*a, cwd):
    return subprocess.run(["git", *a], cwd=str(cwd), capture_output=True, text=True)


def _main_and_worktree(tmp_path):
    """A synthetic main repo and a REAL linked worktree of it, each with the checkout's own tools/repo_root.py
    and a stub deploy_field.py -- the shape test_builddoc_own_id.py fences the Workspace with. The scratch repo
    the other fences use has no repo_root.py, so main_repo_root answers itself and a fence there cannot tell
    the MAIN repo's undo home from the worktree's."""
    resolver = _REPO / "tools" / "repo_root.py"
    if not resolver.is_file() or shutil.which("git") is None:
        pytest.skip("needs git + the repo-only tools/repo_root.py")
    main = tmp_path / "main"
    main.mkdir()
    if _git("init", cwd=main).returncode:
        pytest.skip("git init failed in tmp_path")
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-m", "i", cwd=main)
    wt = tmp_path / "wt"
    if _git("worktree", "add", "--detach", str(wt), cwd=main).returncode:
        pytest.skip("git worktree add failed")
    for r in (main, wt):
        (r / "tools").mkdir()
        shutil.copyfile(resolver, r / "tools" / "repo_root.py")
        (r / "tools" / "deploy_field.py").write_text("# stub\n", encoding="utf-8")
    if jobs.main_repo_root(wt) != main:
        pytest.skip("this git cannot answer --git-common-dir --path-format=absolute")
    return main, wt


def test_an_install_from_a_worktree_parks_its_undo_in_the_main_repo(root, tmp_path, monkeypatch):
    main, wt = _main_and_worktree(tmp_path)
    live = _live_folder(tmp_path / "game")
    _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, repo=wt, game_mod_fn=lambda: live)
    assert ed.repo == wt and ed.has_tools
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    assert list((main / "backups").rglob("DictionaryPatch.txt")), "the snapshot belongs in the MAIN repo"
    revert = _the_install_revert(main / "tools" / "scroll_out")
    assert revert.is_file() and any(str(revert) in m for m in msgs)
    assert not list((wt / "tools" / "scroll_out").glob("revert_install*.py")), "never parked in the worktree"
    assert not (wt / "backups").exists() and not (wt / "tools" / "scroll_out").exists(), \
        "a worktree is ephemeral: the live install's only undo must not be parked in it"


def test_revert_from_a_worktree_finds_the_slots_script_in_the_main_repo(root, tmp_path):
    main, wt = _main_and_worktree(tmp_path)
    ed = _editor(root, tmp_path, repo=wt)
    (wt / "tools" / "scroll_out").mkdir(parents=True)
    (wt / "tools" / "scroll_out" / "revert_deploy_4003.py").write_text("# a worktree's stray copy\n")
    runs = []
    ed._run = lambda fn, *a, **k: runs.append(a)
    ed._ask_yes_no = lambda title, msg: pytest.fail("deploy_field writes its undo into the MAIN repo only")
    ed.on_revert()
    assert not runs and "Nothing to revert" in _log_text(ed)

    own = main / "tools" / "scroll_out" / "revert_deploy_4003.py"
    own.parent.mkdir(parents=True)
    own.write_text("# this slot's undo\n")
    ed._ask_yes_no = lambda title, msg: True
    ed.on_revert()
    argv, tid = runs[0]
    assert Path(argv[-1]) == own and tid == 4003


# ------------------------------------- a bare launch (main() -> EditorApp(root, path)) finds its checkout
def test_a_bare_launch_resolves_the_checkout_through_default_repo(root, tmp_path, monkeypatch):
    """main() builds EditorApp(root, path) with no repo=: the ctor must spend _default_repo (through
    jobs.resolve_dev_repo), or the dev checkout silently loses Build & Test and Revert test."""
    repo = _scratch_repo(tmp_path)
    monkeypatch.setattr(app, "_default_repo", lambda: repo)
    f = tmp_path / "X.field.toml"
    f.write_text(_TOML, encoding="utf-8")
    ed = app.EditorApp(root, f, game_mod_fn=lambda: None)
    assert ed.repo == repo and ed.has_tools and hasattr(ed, "btn_test")


def test_default_repo_is_the_checkout_this_module_runs_from():
    """Read-only: it only looks for tools/deploy_field.py. Skipped for an installed copy (no checkout)."""
    if not jobs.has_deploy_tools(_REPO):
        pytest.skip("not a source checkout (no tools/deploy_field.py)")
    if Path(app.__file__).resolve().parents[3] != _REPO:
        pytest.skip("ff9mapkit was imported from somewhere other than this checkout")
    got = app._default_repo()
    assert got == _REPO and jobs.has_deploy_tools(got)


# ================================================================== E4: a parse error keeps the row
def test_a_parse_error_keeps_the_tree_on_the_row_being_edited(root, tmp_path, _clean_room):
    ed = _editor(root, tmp_path)
    _var(ed, "id").set("abc")
    ed.tree.focus("npc:0")                            # what a browse-mode click does (ttk BrowseTo): focus,
    ed.tree.selection_set("npc:0")                    # then select
    _pump(root)
    assert ed._active_iid() == "field", "the form still edits the Field row"
    assert ed.tree.selection() == ("field",), "the tree must say so, not highlight the clicked row"
    assert ed.tree.focus() == "field", "the arrow keys walk from the focus item: it must come back too"
    assert len(_clean_room) == 1, ("the restored selection re-entered the failing commit "
                                   f"({len(_clean_room)} error boxes)")

    _var(ed, "id").set("30999")                       # fixed -> the same click now moves
    ed.tree.selection_set("npc:0")
    _pump(root)
    assert ed._active_iid() == "npc:0" and ed.tree.selection() == ("npc:0",)
    assert len(_clean_room) == 1


def test_selecting_the_mounted_row_is_a_no_op(root, tmp_path, _clean_room):
    """The guard's other face: re-selecting the row being edited does not commit (so a bad value there is
    not re-reported) and does not rebuild the form under the cursor."""
    ed = _editor(root, tmp_path)
    form_widgets = ed.form.winfo_children()
    _var(ed, "id").set("abc")
    ed.tree.selection_set("field")
    _pump(root)
    assert not _clean_room and ed.form.winfo_children() == form_widgets


# ================================================================== D1 in the Tk editor (integration)
# The forms lane fenced these in the Workspace; the Tk editor shares forms.py, so the same raise reached it.
_UNSHOWABLE_EVENT = _TOML + '\n[[event]]\nname = "gift"\nmessage = "here"\ngive_item = [true, 1]\n'
_UNSHOWABLE_OPTION = (_TOML + '\n[[choice]]\nnpc = "Vivi"\nprompt = "Well?"\n\n'
                      '[[choice.options]]\ntext = "Yes"\n\n'
                      '[[choice.options]]\ntext = "Gift"\ngive_item = [true, 1]\n')


def _form_text(ed):
    return " ".join(w.cget("text") for w in ed.form.winfo_children() if w.winfo_class() == "TLabel")


def test_apply_clears_the_sibling_a_field_folds():
    """The save rule the Workspace spends (forms.owned_keys): a box that folds a sibling key owns it too, so a
    write never leaves the old ``count = 5`` beside the new item."""
    from ff9mapkit.editor import forms
    spec = [f for f in forms.CHEST_SPEC if f.key == "item"]
    assert spec and spec[0].folds == "count"
    row = {"item": ["Potion", 3], "count": 5, "pos": [1, 2]}
    app._apply(row, spec, {"item": ["Ether", 2]})
    assert row == {"item": ["Ether", 2], "pos": [1, 2]}


def test_a_row_the_form_cannot_show_says_so_and_rides_along(root, tmp_path, _clean_room):
    ed = _editor(root, tmp_path, toml=_UNSHOWABLE_EVENT)
    _select(ed, root, "event:0")
    text = _form_text(ed)
    assert "cannot show this row" in text and "Give item" in text and "X.field.toml" in text, text
    assert ed.active is None and not ed.getters, "no form is built around a value it would guess at"
    _select(ed, root, "npc:0")                        # the row is no trap: the next click moves on
    assert ed._active_iid() == "npc:0"
    assert ed.on_save() is not False and not _clean_room
    assert "give_item = [true, 1]" in ed.doc.path.read_text(encoding="utf-8")


def test_an_option_the_form_cannot_show_is_never_overwritten_and_never_traps_the_close(root, tmp_path):
    ed = _editor(root, tmp_path, toml=_UNSHOWABLE_OPTION)
    _select(ed, root, "choice:0")
    lb = ed.opt_widgets["listbox"]
    lb.selection_set(0)
    ed._opt_load(None)
    assert ed.opt_widgets["vars"]["text"].get() == "Yes"
    lb.selection_clear(0, "end")
    lb.selection_set(1)
    ed._opt_load(None)                                # used to raise and leave "Yes" in the boxes, option 2 selected
    assert lb.curselection() == (), "Update selected must have no target: it would write 'Yes' over option 2"
    assert ed.opt_widgets["vars"]["text"].get() == ""
    ed._opt_apply(append=False)                       # an empty option is refused; nothing is written
    assert ed.doc.data["choice"][0]["options"][1] == {"text": "Gift", "give_item": [True, 1]}

    lb.selection_set(1)                               # however the selection came back, the close gate never raises
    ed._ask_yes_no = lambda title, msg: True
    destroyed = []
    root.destroy = lambda: destroyed.append(True)
    _close(root)
    assert destroyed == [True]


_HAND_FIX = 'give_item = ["Potion", 1]'


def _hand_fixed(root, tmp_path):
    """The 'cannot show' page's own advice, taken: an NPC line edited here (folded, not saved), the event's
    page says to fix it in the file by hand, and the author does -- in another editor, while this one is open."""
    ed = _editor(root, tmp_path, toml=_UNSHOWABLE_EVENT)
    _select(ed, root, "npc:0")
    _var(ed, "dialogue").set("hello there")
    _select(ed, root, "event:0")                      # folds the NPC edit; the event's page asks for a hand fix
    assert "by hand" in _form_text(ed)
    p = ed.doc.path
    p.write_text(p.read_text(encoding="utf-8").replace("give_item = [true, 1]", _HAND_FIX), encoding="utf-8")
    return ed, p


@pytest.mark.parametrize("how", ["re-open", "close", "save"])
def test_a_save_never_writes_the_stale_copy_over_a_hand_fix_unasked(root, tmp_path, how):
    """Re-Open of the same file and the close button now offer to save first; a Yes there (or the toolbar Save)
    wrote this editor's copy -- the unshowable row included -- over the hand fix the page had just asked for,
    and said nothing. A file that changed on disk is asked about first; No writes nothing."""
    ed, p = _hand_fixed(root, tmp_path)
    asked, destroyed = [], []
    ed._ask_yes_no_cancel = lambda title, msg: True   # "Save changes ...?" -> Yes
    ed._ask_yes_no = lambda title, msg: asked.append(title) or False   # "...write over it?" -> No
    root.destroy = lambda: destroyed.append(True)
    if how == "re-open":
        assert ed.open_path(p) is False
    elif how == "close":
        _close(root)
        assert not destroyed, "a save the author declined closed the window anyway"
    else:
        assert ed.on_save() is False
    assert asked == ["File changed on disk"], asked
    assert _HAND_FIX in p.read_text(encoding="utf-8"), "the hand fix was overwritten"
    ed._ask_yes_no = lambda title, msg: True          # an explicit overwrite still writes, as asked
    assert ed.on_save() is not False
    assert "give_item = [true, 1]" in p.read_text(encoding="utf-8")


def test_an_option_with_a_bare_give_item_is_not_rewritten_into_a_gift(root, tmp_path):
    """An option's give_item must be a list (Check refuses ``"Potion"``). The option boxes showed it as
    'Potion, 1', so 'Update selected' after any other edit wrote ``["Potion", 1]`` -- a gift the build had
    refused. It is a row the form cannot show now: no target for Update selected, the row rides along."""
    ed = _editor(root, tmp_path, toml=_TOML + '\n[[choice]]\nnpc = "Vivi"\nprompt = "Well?"\n\n'
                 '[[choice.options]]\ntext = "Yes"\ngive_item = "Potion"\n\n[[choice.options]]\ntext = "No"\n')
    msgs = []
    ed.post = msgs.append
    _select(ed, root, "choice:0")
    lb = ed.opt_widgets["listbox"]
    lb.selection_set(0)
    ed._opt_load(None)
    assert lb.curselection() == (), "Update selected kept a target the boxes cannot show"
    assert any("cannot be shown" in m and "Give item" in m for m in msgs), msgs
    ed.opt_widgets["vars"]["gil"].set("5")
    ed._opt_apply(append=False)                       # no text, no target: refused, nothing written
    assert ed.doc.data["choice"][0]["options"][0] == {"text": "Yes", "give_item": "Potion"}

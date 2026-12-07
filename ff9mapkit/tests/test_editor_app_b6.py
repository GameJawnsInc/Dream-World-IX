"""Tk form-editor fences, batch 6 (GUI audit): ``ff9mapkit edit`` (editor/app.py).

  E1  closing the window, or New, asks before dropping unsaved edits (it used to discard them silently);
  E2  "Build to game" installs into the PINNED mod folder, snapshots it first, keeps the folder's other
      registrations, and refuses before writing a byte;
  E3  Build & Test labels, deploys (--id) and reverts ONE slot -- the checkout's pinned id, else 4003 --
      and Revert resolves that slot's own script at click time, never the generic latest one;
  E4  a parse error keeps the tree on the row the form is still editing, without re-entering the commit.

Nothing here touches the developer's machine: the dev checkout is a scratch tree (ctor seam ``repo=``), the
game install is a scratch folder (ctor seam ``game_mod_fn=`` or a patched ``config.find_game_path``), every
prompt is answered through an instance seam or a stub, ``subprocess.run`` refuses, and the deploy env vars
are cleared. A test needing a Tk root skips cleanly where Tk cannot open one.
"""
from __future__ import annotations

from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

import _tkinter                                       # noqa: E402

from ff9mapkit import build, config                   # noqa: E402
from ff9mapkit.editor import app, jobs                # noqa: E402

_TOML = ('[field]\nid = 30999\nname = "X"\narea = 11\n\n'
         '[[npc]]\nname = "Vivi"\npreset = "vivi"\ndialogue = "hi"\n')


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
    monkeypatch.setattr(app.subprocess, "run", _no_subprocess)
    monkeypatch.setattr(app.subprocess, "Popen", _no_subprocess)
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


def _editor(root, tmp_path, *, pin=None, game_mod_fn=lambda: None, **kw):
    repo = _scratch_repo(tmp_path, pin)
    f = tmp_path / "X.field.toml"
    f.write_text(_TOML, encoding="utf-8")
    ed = app.EditorApp(root, f, repo=repo, game_mod_fn=game_mod_fn, **kw)
    _pump(root)                                       # the load's reselect mounts the Field form
    assert ed._active_iid() == "field"
    return ed


def _var(ed, key):
    return ed.getters[key].__self__                   # the form's tk Variable behind a getter


def _log_text(ed):
    return ed.status.get("1.0", "end")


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


def test_closing_with_a_bad_value_in_the_form_stays_open(root, tmp_path, _clean_room):
    ed = _editor(root, tmp_path)
    _var(ed, "id").set("abc")
    destroyed = []
    root.destroy = lambda: destroyed.append(True)
    ed._ask_yes_no_cancel = lambda title, msg: False      # even a "discard" answer is never reached
    _close(root)
    assert not destroyed, "a value that does not parse must not be dropped by closing"
    assert _clean_room, "the parse error is reported"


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
    ed._run = lambda fn, *a: runs.append((fn.__name__, a))
    ed.on_build_game()
    target = game / "FF9CustomMap-lane"
    assert runs == [("_build", (str(target), True))]
    assert str(target) in asked[0] and "backed up first" in asked[0]


def test_install_snapshots_first_then_keeps_the_folders_other_fields(root, tmp_path, monkeypatch):
    live = _live_folder(tmp_path / "game")
    seen = {}

    def _at_build(out):                                   # what exists the moment the first byte is written
        backups = ed.repo / "backups"
        seen["backup"] = [p.read_text(encoding="utf-8") for p in backups.rglob("DictionaryPatch.txt")]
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


def test_build_to_game_drives_the_snapshot_through_its_own_click(root, tmp_path, monkeypatch):
    """The call-site fence: the button itself, not just _build, spends the snapshot + preserve."""
    live = _live_folder(tmp_path / "game")
    calls = _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    ed._ask_yes_no = lambda title, msg: True
    ed._run = lambda fn, *a: fn(*a)
    ed.post = lambda m: None
    ed.on_build_game()
    assert calls and calls[0]["out"] == live and calls[0]["preserve_existing"] is True
    assert list((ed.repo / "backups").rglob("DictionaryPatch.txt")), "no snapshot was taken"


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
    live = _live_folder(tmp_path / "game")
    calls = _fake_build(monkeypatch)
    monkeypatch.setattr(jobs, "snapshot_mod_folder", lambda *a, **k: None)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: live)
    msgs = []
    ed.post = msgs.append
    ed._build(str(live), True)
    assert not calls, "an install that could not be undone must not run"
    assert any("could not be written" in m and "Nothing was installed" in m for m in msgs)


def test_no_install_found_builds_into_the_picked_folder_without_a_snapshot(root, tmp_path, monkeypatch):
    out = tmp_path / "staging"
    calls = _fake_build(monkeypatch)
    ed = _editor(root, tmp_path, game_mod_fn=lambda: None)
    monkeypatch.setattr(app.filedialog, "askdirectory", lambda **k: str(out))
    asked = []
    ed._ask_yes_no = lambda title, msg: asked.append(msg) or True
    ed._run = lambda fn, *a: fn(*a)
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
    ed._run = lambda fn, *a: runs.append(a)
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
    ed._run = lambda fn, *a: runs.append(a)
    ed.on_test()
    argv, _tid = runs[0]
    assert argv[argv.index("--id") + 1] == "4003", "--id passed explicitly, never left to the tool"


def test_revert_runs_the_slots_own_script_resolved_at_click_time(root, tmp_path):
    ed = _editor(root, tmp_path, pin="id = 30123\n")
    scroll = ed.repo / "tools" / "scroll_out"
    scroll.mkdir(parents=True)
    (scroll / "revert_deploy.py").write_text("# the generic LATEST -- maybe another session's room\n")
    runs = []
    ed._run = lambda fn, *a: runs.append(a)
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


# ================================================================== E4: a parse error keeps the row
def test_a_parse_error_keeps_the_tree_on_the_row_being_edited(root, tmp_path, _clean_room):
    ed = _editor(root, tmp_path)
    _var(ed, "id").set("abc")
    ed.tree.selection_set("npc:0")                    # what a click on another row does
    _pump(root)
    assert ed._active_iid() == "field", "the form still edits the Field row"
    assert ed.tree.selection() == ("field",), "the tree must say so, not highlight the clicked row"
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

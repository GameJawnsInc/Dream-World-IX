"""Shell fences, batch 5 (GUI audit): the stale-buffer write guard, Preferences Cancel, the --smoke prefs pin,
undo focus for Camera / Chocobo, the escaped story-beat placeholder, the per-job QProcess leak, and the
gui_snap insp:turned chain.

Offscreen: behaviour, data and colour only -- no width claim. Every file lives under tmp_path; the prefs
store is the root conftest's per-test pin (plus prefs._path below); nothing reads the real install.
"""
from __future__ import annotations

import ast
import inspect
import json
import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QProcess                              # noqa: E402
from PySide6.QtGui import QTextDocument                                  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QDialog           # noqa: E402

from ff9mapkit import prefs, provision                                   # noqa: E402
from ff9mapkit.editor.model import FieldDoc                              # noqa: E402
from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.workspace import shell                                    # noqa: E402

_M = "X"                                              # open_field keys the member by its [field] NAME
_TOML = '[field]\nid = 30999\nname = "X"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n'
_REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_motion_leak():
    """Preferences Cancel runs anim.configure(prefs.motion()); keep the suite baseline (motion OFF)."""
    from ff9mapkit.workspace import anim
    yield
    anim.set_enabled(False)


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    p = tmp_path / "X.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    assert w.open_field(p)
    yield w
    w.hide()


def _hand_edit(path: Path, area: int) -> None:
    """What another editor does: rewrite the file by hand (a comment the regenerating writer would drop)."""
    path.write_text(_TOML.replace("area = 11", f"area = {area}  # hand edit"), encoding="utf-8")


# ---------------------------------------------------------------- row 1: the stale-buffer write guard
def test_fielddoc_knows_when_its_file_moved(tmp_path):
    p = tmp_path / "f.field.toml"
    p.write_text(_TOML, encoding="utf-8")
    doc = FieldDoc.load(p)
    assert not doc.changed_on_disk()
    _hand_edit(p, 12)
    assert doc.changed_on_disk(), "a hand edit after load must read as a change"
    doc.save()
    assert not doc.changed_on_disk(), "its own write is the new baseline"
    assert not FieldDoc.new(tmp_path / "n.field.toml").changed_on_disk()   # never on disk here


def test_check_reloads_a_clean_doc_instead_of_overwriting_a_hand_edit(win):
    path = win.member_paths[_M]
    _hand_edit(path, 12)
    assert win._ensure_saved()                         # Check's pre-save, on a doc nobody touched
    assert "# hand edit" in path.read_text(encoding="utf-8"), "Check rewrote the hand-edited file"
    assert win._docs[_M].data["field"]["area"] == 12, "the buffer did not follow the file"
    assert _M not in win._dirty_members()


@pytest.mark.parametrize("answer", ["cancel", "reload", "overwrite"])
def test_a_dirty_doc_over_a_moved_file_asks_first(win, answer):
    path = win.member_paths[_M]
    asked = []
    win._ask_disk_conflict = lambda m: (asked.append(m), answer)[1]   # the instance seam
    win._docs[_M].data["field"]["area"] = 20
    win._touch(_M)
    _hand_edit(path, 12)
    win._save_all()
    assert asked == [_M], "a dirty buffer over a moved file was written without asking"
    text = path.read_text(encoding="utf-8")
    if answer == "cancel":
        assert "# hand edit" in text and win._docs[_M].data["field"]["area"] == 20
        assert _M in win._dirty_members()               # the edit is kept here, still unsaved
    elif answer == "reload":
        assert "# hand edit" in text and win._docs[_M].data["field"]["area"] == 12
        assert _M not in win._dirty_members()
    else:
        assert "# hand edit" not in text and "area = 20" in text
        assert _M not in win._dirty_members()


def _problems(win) -> str:
    return " | ".join(win.problems.item(i).text() for i in range(win.problems.count()))


def test_save_all_names_a_reload_and_counts_it_neither_saved_nor_failed(win):
    """The guard rides the ONE writer, _write_dirty: a member reloaded instead of written is said in
    Problems, and Save All still reports nothing left unsaved (the buffer IS the file)."""
    win._ask_disk_conflict = lambda m: "reload"
    win._docs[_M].data["field"]["area"] = 20
    win._touch(_M)
    _hand_edit(win.member_paths[_M], 12)
    assert win._save_all() is True
    assert f"{_M}: changed on disk -- reloaded" in _problems(win)
    assert _M not in win._save_left["members"]


def test_save_all_counts_a_kept_edit_as_a_failure_with_its_reason(win):
    win._ask_disk_conflict = lambda m: "cancel"
    win._docs[_M].data["field"]["area"] = 20
    win._touch(_M)
    _hand_edit(win.member_paths[_M], 12)
    assert win._save_all() is False, "Save All reported success over an edit that never reached disk"
    assert f"{_M}: {shell._KEPT_OVER_DISK}" in _problems(win)
    assert _M in win._save_left["members"]                 # -> F9 / Build refuse to deploy it stale


def test_the_close_prompt_stops_on_a_kept_edit_without_a_second_question(win, monkeypatch):
    monkeypatch.delenv("QT_QPA_PLATFORM")                   # past the headless early-out (the platform is up)
    win._ask_unsaved_fields = lambda dirty: "save"
    win._ask_disk_conflict = lambda m: "cancel"
    win._confirm = lambda *a: pytest.fail("asked 'continue and lose them?' after the author chose to keep them")
    win._docs[_M].data["field"]["area"] = 20
    win._touch(_M)
    _hand_edit(win.member_paths[_M], 12)
    assert win._maybe_prompt_unsaved() is False
    assert "# hand edit" in win.member_paths[_M].read_text(encoding="utf-8")


def test_the_conflict_seam_answers_overwrite_offscreen(win):
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"
    assert shell.Workspace._ask_disk_conflict(win, _M) == "overwrite"   # the old behaviour: never blocks


def test_an_unmoved_file_is_written_without_asking(win):
    win._ask_disk_conflict = lambda m: pytest.fail("asked about a file nobody else touched")
    win._docs[_M].data["field"]["area"] = 21
    win._touch(_M)
    win._save_all()
    assert "area = 21" in win.member_paths[_M].read_text(encoding="utf-8")


# ---------------------------------------------------------------- row 2: Preferences Cancel
def _scripted_dialog(monkeypatch, script):
    """Swap shell's QDialog NAME (never a patch of the live Qt class -- the shiboken override-cache poison)."""
    class _ScriptedExec(QDialog):
        def exec(self):
            return script(self)

    monkeypatch.setattr(shell, "QDialog", _ScriptedExec)


def test_preferences_cancel_reverts_the_painted_scale_and_density(app, tmp_path, monkeypatch):
    from ff9mapkit.workspace import forms_qt
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    monkeypatch.setattr(forms_qt, "_TEXT_SCALE", forms_qt._TEXT_SCALE)   # restored after, whatever happens
    w = shell.Workspace(pick_palette("dark"))
    w._apply_text_scale(100)
    w._apply_density("comfortable")
    want_band = w._hero.height()

    def script(dlg):
        combos = dlg.findChildren(QComboBox)
        scale = next(c for c in combos if c.itemData(0) == prefs.TEXT_SCALES[0])
        dens = next(c for c in combos if c.findData("compact") >= 0)
        scale.setCurrentIndex(scale.findData(150))      # the live preview
        dens.setCurrentIndex(dens.findData("compact"))
        assert forms_qt._TEXT_SCALE == 150 and w._hero._scale == 150   # ...took effect
        dlg.reject()                                    # Cancel
        return 0

    _scripted_dialog(monkeypatch, script)
    w._open_preferences()
    assert w._text_scale == 100 and w._density == "comfortable"
    assert forms_qt._TEXT_SCALE == 100, "forms_qt kept the previewed 150% after Cancel"
    assert w._hero._scale == 100 and w._hero._density == "comfortable", "the hero band kept the preview"
    assert w._hero.height() == want_band
    w.close()


# ---------------------------------------------------------------- row 3: --smoke never writes real prefs
def test_smoke_main_reads_a_copy_of_prefs_and_writes_none(app, tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("FF9MAPKIT_NO_THUMBS", "1")
    real_cfg = provision._user_dir("config")            # the conftest's per-test pin: the "real" store here
    real_cfg.mkdir(parents=True, exist_ok=True)
    seeded = json.dumps({"guided": False, "deploy_dest": "own", "recent": []})
    (real_cfg / "prefs.json").write_text(seeded, encoding="utf-8")
    seen = {}

    def fake_smoke(win):
        seen["guided"] = prefs.guided()                 # the copy carries the owner's prefs in...
        seen["path"] = prefs._path()
        prefs.set_guided(True)                          # ...and what the smoke writes goes to the copy
        prefs.set_deploy_dest("test")
        win.close()

    monkeypatch.setattr(shell, "_smoke", fake_smoke)
    shell.main(["ff9_workspace", "--smoke"])
    assert seen["guided"] is False, "the smoke no longer reads the machine's prefs (the hostile fence goes inert)"
    assert Path(seen["path"]).parent != real_cfg
    assert (real_cfg / "prefs.json").read_text(encoding="utf-8") == seeded, "--smoke wrote the real prefs.json"
    assert provision._user_dir("config") == real_cfg, "the smoke pin leaked past main()"
    assert not Path(seen["path"]).parent.exists(), "the scratch config dir was left behind"


# ---------------------------------------------------------------- row 4: undo focus for Camera / Chocobo
def test_undo_of_a_camera_edit_lands_on_the_camera_panel(win):
    mounted = []
    real = win._mount_camera
    win._mount_camera = lambda m: (mounted.append(m), real(m))[1]
    assert win._apply_entry_settle(_M, "45")
    mounted.clear()
    win.tabs.setCurrentWidget(win.behavior_doc)         # undo from ANOTHER tab must bring the Editor forward
    win._undo()
    assert mounted == [_M], "undo of 'edit camera' did not reopen the Camera panel"
    assert win.tabs.currentWidget() is win.editor_page, "the undo remounted the panel out of sight"
    assert "entry_settle" not in (win._docs[_M].data.get("camera") or {})


def test_undo_of_a_chocobo_edit_lands_on_the_chocobo_form(win):
    mounted = []
    win._mount_chocobo = lambda m: mounted.append(m)    # the real panel needs a forest .eb
    win._docs[_M].data["chocobo"] = {"tuning": {"timer": 30}}
    win._checkpoint(_M, "edit chocobo", "chocobo")
    win._undo()
    assert mounted == [_M], "undo of 'edit chocobo' did not reopen the Chocobo form"
    assert "chocobo" not in win._docs[_M].data


# ---------------------------------------------------------------- row 5: the <beat> placeholder
def test_the_story_beat_placeholder_survives_the_rich_text_card(win):
    assert "_STARTUP_BEAT_NOTE" in inspect.getsource(shell.Workspace._load_logic_map)   # the call site
    item = win._mk("logic_root", "Script", "logic")
    item.setData(0, shell._DETAIL, ["2 entries, 3 routines", shell._STARTUP_BEAT_NOTE])
    win._inspect(item, win._payload(item), _M)
    doc = QTextDocument()
    doc.setHtml(win.insp_body.text())
    assert "[startup] scenario = <beat> to land" in doc.toPlainText()


# ---------------------------------------------------------------- row 6: a QProcess per job
def test_each_job_frees_the_previous_finished_process(win, tmp_path):
    nope = str(tmp_path / "no-such-program.exe")
    for _ in range(3):
        assert win.run_job([nope], cwd=tmp_path, subject="Probe")
        for _i in range(50):
            if win.proc.state() == QProcess.ProcessState.NotRunning:
                break
            QApplication.processEvents()
        assert win.proc.state() == QProcess.ProcessState.NotRunning
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    procs = win.findChildren(QProcess)
    assert len(procs) == 1, f"{len(procs)} QProcess objects parented to the window after 3 jobs"


# ---------------------------------------------------------------- row 7: gui_snap insp:turned
def test_gui_snap_turned_and_crowded_are_one_chain_and_the_window_always_closes():
    """Structural, on purpose: gui_snap repoints LOCALAPPDATA at import and refuses offscreen, so it cannot
    be imported into the suite. The defect was structural too -- a bare `if` sent "turned" into the
    crowded branch's `else`, which asserts the very screen mark turned had just proved."""
    tree = ast.parse((_REPO / "tools" / "gui_snap.py").read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "snap_inspector")

    def is_state(node, value):
        return (isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == "state"
                and isinstance(node.comparators[0], ast.Constant) and node.comparators[0].value == value)

    turned = next(n for n in ast.walk(fn) if isinstance(n, ast.If) and is_state(n.test, "turned")
                  and "screen_mark_rect" in ast.unparse(ast.Module(n.body, [])))   # the CHECK, not the setup
    assert len(turned.orelse) == 1 and isinstance(turned.orelse[0], ast.If) \
        and is_state(turned.orelse[0].test, "crowded"), "insp: `crowded` is not an elif of `turned`"
    tries = [n for n in ast.walk(fn) if isinstance(n, ast.Try)]
    assert any(any(isinstance(c, ast.Call) and getattr(c.func, "id", None) == "_close"
                   for s in t.finalbody for c in ast.walk(s)) for t in tries), \
        "insp: the window is not closed in a finally -- a failed check leaks it"


# ---------------------------------------------------------------- the review of batch 5
def test_a_timestamp_only_change_keeps_the_undo_history(win):
    """A job (Trace regenerate) or an editor re-saving the file unchanged moves only its mtime: a clean
    buffer is not reloaded, so the field's undo history survives."""
    import os
    import time
    win._checkpoint(_M, "seed", None)
    win._docs[_M].data["field"]["area"] = 20
    win._touch(_M)
    win._checkpoint(_M, "area", None)
    assert win._save_all() is True
    before = sum(1 for r in win._undo_stack if r.member == _M)
    path = win.member_paths[_M]
    data = path.read_bytes()
    time.sleep(0.02)
    path.write_bytes(data)
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
    assert win._docs[_M].changed_on_disk()
    reloaded = []
    real = win._reload_member
    win._reload_member = lambda m: reloaded.append(m) or real(m)
    assert win._ensure_saved()
    assert not reloaded, "an unchanged file was reloaded"
    assert sum(1 for r in win._undo_stack if r.member == _M) == before, "undo history was wiped"
    assert not win._docs[_M].changed_on_disk(), "the doc adopted the file as it is"


def test_a_save_refeeds_the_behavior_tab_it_shows(win, monkeypatch):
    """The Behavior doc's compile report reads the doc's dirty flag; a save that never reached it left a
    false 'unsaved edits not included' (or a false STALE after Save All then Compile)."""
    fed = []
    monkeypatch.setattr(win, "_behavior_target", lambda: _M)
    monkeypatch.setattr(win, "_feed_behavior", lambda: fed.append(1))
    win.tabs.setCurrentWidget(win.behavior_doc)
    win._mark_clean(_M)
    assert fed, "a save on the field the Behavior tab shows must re-feed it"
    fed.clear()
    win.tabs.setCurrentWidget(win.editor_page)
    win._mark_clean(_M)
    assert not fed, "a hidden Behavior tab is fed on its next show, not on every save"

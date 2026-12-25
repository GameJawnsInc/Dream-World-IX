"""The job loop's bookkeeping (GUI audit, batch 3).

* A deploy's destination is read at LAUNCH: a project opened mid-run moved the Build tab, and the finish
  read the moved tab (a wrong Copy-warp, an Undo that would revert another field).
* A job is a deploy by kind, not by the word: "Revert campaign deploy" set the just-deployed state.
* A refused job start said nothing; F9 announced "Deploying..." over a running job.
* The pipe's read boundaries split lines; the child ran buffered.
* The save editors' Preview replaced the whole Output log (and orphaned the Jobs index).
* "Deploy & re-wire" read its mod folder when the deploy ENDED.

Prefs are isolated by the root conftest; the deploy-snapshot store is pinned to a temp dir here.
"""
from __future__ import annotations

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QProcess                                              # noqa: E402
from PySide6.QtWidgets import QApplication                                       # noqa: E402

from ff9mapkit.editor.theme import pick_palette                                  # noqa: E402
from ff9mapkit.workspace import anim                                             # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(app, monkeypatch, tmp_path):
    from ff9mapkit.editor import deploysnap
    from ff9mapkit.workspace.shell import Workspace, _apply_app_theme
    monkeypatch.setattr(deploysnap, "snap_dir", lambda: tmp_path / "deploysnap")   # never the user's cache
    anim.set_enabled(False)
    _apply_app_theme(app, pick_palette("dark"))
    w = Workspace(pick_palette("dark"))
    monkeypatch.setattr(w.world_doc, "shutdown", lambda: None)
    w.show()
    app.processEvents()
    yield w
    p = getattr(w, "proc", None)
    if p is not None and p.state() != QProcess.ProcessState.NotRunning:
        p.kill()
        p.waitForFinished(3000)
    w.close()


def _wait_done(win, app):
    win.proc.waitForFinished(10000)
    for _ in range(50):
        app.processEvents()
        if not win._busy:
            return
    raise AssertionError("the job never finished")


@pytest.mark.parametrize("subject, is_deploy", [
    ("Deploy to test field 4003", True),
    ("Install to game", True),
    ("Deploy campaign", True),
    ("Revert campaign deploy", False),
    ("Revert test field 4003", False),
    ("Journey deploy playbook (dry-run)", False),
    ("Build", False),
])
def test_a_deploy_is_a_kind_not_a_word(subject, is_deploy):
    from ff9mapkit.workspace.shell import Workspace
    assert Workspace._is_deploy_job(subject) is is_deploy


def test_a_refused_start_says_why(win, app):
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(30)"], subject="Import 100")
    assert win.run_job([sys.executable, "-c", "pass"], subject="Build") is False
    msg = win.statusBar().currentMessage()
    assert "Import 100" in msg and "still running" in msg


def test_f9_over_a_running_job_says_so_before_saving(win, app, tmp_path, monkeypatch):
    f = tmp_path / "A.field.toml"
    f.write_text('[field]\nid = 4008\nname = "A"\narea = 11\n', encoding="utf-8")
    win.build_deploy.path.setText(str(f))
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(30)"], subject="Import 100")
    monkeypatch.setattr(win, "_save_all", lambda **k: pytest.fail("F9 must not save over a running job"))
    win._deploy_now()
    assert "still running" in win.statusBar().currentMessage()


def test_the_deploy_destination_is_read_at_launch(win, app, tmp_path):
    a = tmp_path / "A.field.toml"
    b = tmp_path / "B.field.toml"
    for p, fid in ((a, 4008), (b, 4009)):
        p.write_text(f'[field]\nid = {fid}\nname = "{p.stem[0]}"\narea = 11\n', encoding="utf-8")
    win.build_deploy.path.setText(str(a))
    assert win.run_job([sys.executable, "-c", "print('ok')"], subject="Deploy to test field 4003",
                       field_id=4003)
    win.build_deploy.path.setText(str(b))             # another project opened while it ran
    _wait_done(win, app)
    assert win._deployed_target == str(a), "the finish read the Build tab as it is NOW"
    assert not win._deployed_revertible, "B must not be offered A's Undo"


def test_a_revert_job_is_not_a_deploy(win, app, tmp_path):
    a = tmp_path / "A.field.toml"
    a.write_text('[field]\nid = 4008\nname = "A"\narea = 11\n', encoding="utf-8")
    win.build_deploy.path.setText(str(a))
    win._deployed_target = None
    assert win.run_job([sys.executable, "-c", "pass"], subject="Revert campaign deploy")
    _wait_done(win, app)
    assert win._deployed_target is None


# A stand-in for `deploy-journey --apply`: it stops the way a build does when saved numbers would move.
_MOVES = """
import sys
from ff9mapkit import stamp
if "--reflow-flags" in sys.argv:
    sys.exit(print("deployed", sys.argv[1:]))
moved = stamp.StampDiff(moved_flags=[("CAVE_ROOM1", (8712, 8775), (9736, 9799))], total=1)
sys.exit("ABORT (no game files touched): " + moved.refusal(stamp.GAMES + ", in FF9CustomMap-cave", "game"))
"""


@pytest.mark.parametrize("answer, flags", [(True, ""), (False, ""), (False, "flags = 9000")])
def test_a_deploy_that_moves_saved_numbers_asks_and_goes_on(win, app, monkeypatch, tmp_path, answer, flags):
    """It said "re-run with --reflow-flags", and nothing in the app could do that."""
    bd, asked, after = win.build_deploy, [], []
    monkeypatch.setattr(bd, "_confirm", lambda title, text: asked.append((title, text)) or answer)
    (tmp_path / "campaign.toml").write_text(
        f'[campaign]\nname = "cave"\nmod_folder = "FF9CustomMap-cave"\nid_base = 6100\nflag_base = 8712\nflags_per_field = 64\n'
        f'entry_field = "A"\n\n[[field]]\nname = "A"\nid = 6100\ntoml = "A/A.field.toml"\n{flags}\n', encoding="utf-8")
    bd.path.setText(str(tmp_path / "campaign.toml"))
    bd._stream([sys.executable, "-c", _MOVES, "j.toml", "--apply"], cwd=None, subject="Deploy journey",
               ok_headline="Deployed", then=lambda: after.append("rewired"))
    for _ in range(2 if answer else 1):                 # the second run starts as the first one ends
        win.proc.waitForFinished(10000)
    _wait_done(win, app)
    assert len(asked) == 1 and "saves" in asked[0][1].lower() and "--" not in asked[0][1]
    # The way to keep the numbers: the app has it while a row says none. After that it is the command that the Output names.
    assert ("Write the save numbers down…" in asked[0][1]) is not bool(flags)
    assert ("the Output says how to keep the old ones" in asked[0][1]) is bool(flags)
    log = win.output.toPlainText()
    assert ("deployed ['j.toml', '--apply', '--reflow-flags']" in log) is answer
    assert after == (["rewired"] if answer else []) and bd.go.isEnabled()


def test_any_other_stop_asks_nothing(win, app, monkeypatch):
    bd = win.build_deploy
    monkeypatch.setattr(bd, "_confirm", lambda *a: pytest.fail("nothing to ask"))
    for code in ("import sys; sys.exit('ABORT: the hub does not build')", "print('ok')"):
        bd._stream([sys.executable, "-c", code], cwd=None, subject="Deploy journey", ok_headline="Deployed")
        _wait_done(win, app)
    bd._stream([sys.executable, "-c", _MOVES.replace("--reflow-flags", "--never"), "--reflow-flags"], cwd=None,
               subject="Deploy journey", ok_headline="Deployed")
    _wait_done(win, app)                                # told once already: it is not asked again


class _Pipe:
    def __init__(self, chunks):
        self.chunks = list(chunks)

    def readAllStandardOutput(self):                    # noqa: N802 (Qt name)
        return self.chunks.pop(0) if self.chunks else b""

    def bytesAvailable(self):                           # noqa: N802 (Qt name)
        return 0


def test_a_line_split_across_reads_is_logged_whole(win, app):
    import codecs
    win.output.clear()
    win._job_dec = codecs.getincrementaldecoder("utf-8")("replace")
    win._job_out, win._job_tail = [], ""
    real = win.proc if getattr(win, "proc", None) is not None else None
    win.proc = _Pipe([b"hello wo", b"rld\nnext li"])
    try:
        win._drain_proc()
        assert "hello wo" not in win.output.toPlainText(), "half a line was logged as a line"
        win._drain_proc()
        assert "hello world" in win.output.toPlainText().splitlines()
        win._flush_job_output()
        assert win.output.toPlainText().splitlines()[-1] == "next li", "the job's last line was dropped"
    finally:
        win.proc = real


def test_a_save_editor_preview_appends_to_the_log(win, app):
    win._log("[12:00:00] Deploy to test field 4003", "head")
    win._job_index = [{"head": "[12:00:00] Deploy to test field 4003", "time": "12:00:00",
                       "subject": "Deploy to test field 4003", "code": 0, "stopped": False}]
    win._save_output("PREVIEW BODY")
    text = win.output.toPlainText()
    assert "Deploy to test field 4003" in text and "PREVIEW BODY" in text, "Preview wiped the log"
    assert win._job_index, "the Jobs index must survive a Preview"


def test_the_rewire_uses_the_folder_captured_at_deploy_start(app):
    from pathlib import Path
    from ff9mapkit.workspace.builddoc import BuildDoc
    calls = []
    doc = BuildDoc(pick_palette("dark"), Path(__file__).resolve().parents[2],
                   run=lambda argv, **kw: calls.append(argv) or True, problems=lambda *a, **k: None)
    doc.plan = None                                    # another project is open by the time it fires
    doc._rewire_newgame_after_deploy(4100, mod_folder="FF9CustomMap-camp")
    assert calls and "FF9CustomMap-camp" in [str(a) for a in calls[-1]]


# ------------------------------------------------------------------ the review of batch 3
def test_a_preview_after_a_job_is_not_part_of_that_job(win, app):
    from ff9mapkit.workspace import logfind
    assert win.run_job([sys.executable, "-c", "print('JOB LINE')"], subject="Build")
    _wait_done(win, app)
    win._save_output("PREVIEW BODY")
    heads = [r["head"] for r in win._job_index]
    spans = logfind.job_spans(win.output.toPlainText(), heads)
    build = next(i for i, r in enumerate(win._job_index) if r["subject"] == "Build")
    s, e = spans[build]
    assert "JOB LINE" in win.output.toPlainText()[s:e]
    assert "PREVIEW BODY" not in win.output.toPlainText()[s:e], "the preview ran on inside the job's span"


def test_a_preview_during_a_job_does_not_take_its_verdict(win, app):
    assert win.run_job([sys.executable, "-c", "import time; time.sleep(0.5)"], subject="Build")
    win._save_output("PREVIEW BODY")
    _wait_done(win, app)
    rows = {r["subject"]: r for r in win._job_index}
    assert rows["Build"]["code"] == 0, "the job's verdict landed on the Save editor's row"
    assert rows["Save editor"]["code"] == 0


def test_a_deploy_launched_with_nothing_aimed_marks_no_project(win, app, tmp_path):
    b = tmp_path / "B.field.toml"
    b.write_text('[field]\nid = 4009\nname = "B"\narea = 11\n', encoding="utf-8")
    win.build_deploy.path.setText("")
    win._deployed_target = None
    assert win.run_job([sys.executable, "-c", "print('ok')"], subject="Deploy reskin")
    win.build_deploy.path.setText(str(b))             # a project opened while the reskin deployed
    _wait_done(win, app)
    assert win._deployed_target is None and not win._deployed_revertible


def test_the_new_game_line_reads_every_folder_the_game_loads(app, tmp_path, monkeypatch):
    """A re-wire writes the campaign's own folder, and a hub's deploy the hub's. The line looked in FF9CustomMap alone
    and said "the stock opening" with New Game on the hub."""
    from pathlib import Path
    from ff9mapkit.workspace.builddoc import BuildDoc

    from .test_newgame import HUB, MAIN, _install
    jobs_run = []
    doc = BuildDoc(pick_palette("dark"), Path(__file__).resolve().parents[2],
                   run=lambda argv, **kw: jobs_run.append((argv, kw)) or True, problems=lambda *a, **k: None)
    doc._confirm = lambda *a, **k: True

    def line(stack, **entries):
        doc.game_mod = _install(tmp_path, monkeypatch, stack, entries=entries) / MAIN
        doc._refresh_newgame_status()
        return doc.newgame_status.text()

    assert line([HUB, MAIN]) == "New Game currently uses the stock opening (no custom entry deployed)."
    assert line([MAIN], **{HUB: 4500}) == (
        "New Game currently uses the stock opening. FF9CustomMap-hub has an entry to field 4500, but Memoria.ini does "
        "not load that folder yet.")
    assert line([HUB, MAIN]) == "New Game currently points at field 4500 (FF9CustomMap-hub)."
    assert line([MAIN, HUB], FF9CustomMap=4100) == "New Game currently points at field 4100."

    doc.newgame_id.setText("4100")                          # Point New Game here: the writer finds the folder
    doc.on_set_newgame()
    argv, kw = jobs_run.pop()
    assert argv[-1] == "4100"
    line([HUB, MAIN])                                       # what the job did to the disk...
    doc.newgame_status.setText("")
    kw["on_finished"](1)                                    # ...is shown when it ends, even badly
    assert doc.newgame_status.text() == "New Game currently points at field 4500 (FF9CustomMap-hub)."


def test_pointing_new_game_at_a_mod_that_has_its_own_opening_is_refused_before_it_asks(app, tmp_path, monkeypatch):
    from pathlib import Path
    from ff9mapkit.workspace.builddoc import BuildDoc

    from .test_newgame import MAIN, _install
    said, ran = [], []
    doc = BuildDoc(pick_palette("dark"), Path(__file__).resolve().parents[2],
                   run=lambda argv, **kw: ran.append(argv) or True, problems=lambda *a, **k: None)
    doc._warn = lambda title, text: said.append((title, text))
    doc._confirm = lambda *a, **k: True
    doc.game_mod = _install(tmp_path, monkeypatch, ["Voices", MAIN], entries={"Voices": 50}) / MAIN
    doc.newgame_id.setText("4100")
    doc.on_set_newgame()
    assert not ran and [t for t, _ in said] == ["New Game was not changed"]
    assert said[0][1].startswith("Voices has its own version of the opening")


# ------------------------------------------------------------------ batch 4: a new game path reaches the clip cache
def test_setup_changes_invalidate_the_animation_frames(win, monkeypatch):
    """A clip that missed before the game path was set must render after Setup saves it, no restart."""
    from ff9mapkit.workspace import setupdialog
    seen = {}

    class _Dlg:
        def __init__(self, parent, pal, *, kit_cwd, on_change):
            seen["on_change"] = on_change

        def refresh(self):
            pass

        def exec(self):
            return 0
    monkeypatch.setattr(setupdialog, "SetupHealthDialog", _Dlg)
    monkeypatch.setattr(win, "_setup_dlg", None, raising=False)
    win._open_setup()
    assert seen["on_change"] == win._setup_changed, "THE CALL-SITE LAW: Setup must spend the invalidation"
    calls = []
    monkeypatch.setattr(win.anim_frames, "invalidate", lambda: calls.append(1))
    win._setup_changed()
    assert calls


def test_setup_changes_resume_a_models_fill_the_invalidation_cancelled(win, monkeypatch):
    calls = []
    monkeypatch.setattr(win.anim_frames, "invalidate", lambda: calls.append("invalidate"))
    monkeypatch.setattr(win.models_doc, "resume", lambda: calls.append("resume"))
    win._setup_changed()
    assert calls == ["invalidate", "resume"], "Setup is modal: nothing else re-arms the Models strip"

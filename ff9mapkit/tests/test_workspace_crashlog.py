"""Fences for the Workspace's session crash log (``workspace/crashlog.py``).

The Workspace runs under pythonw, where ``sys.stderr`` is None: before this, a native crash, a slot's
uncaught error, a worker thread's exception and every ``_log.warning`` went nowhere, and the first
Cutscene-tab crash could be traced only from a Windows minidump that cannot name a Python line.

Fenced here: a REAL native crash in a child process names its Python frame (the part only faulthandler can
do), the three non-fatal sinks each land AND still pass through to what was there before, a quiet session
leaves no file, the folder is pruned, an unwritable folder never blocks launch, and the production start-up
spends it. Every test writes to a tmp folder -- none reaches the developer's ``%LOCALAPPDATA%``.
"""
from __future__ import annotations

import inspect
import logging
import os
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest

from ff9mapkit import provision
from ff9mapkit.workspace import crashlog

_KIT = Path(crashlog.__file__).resolve().parents[2]      # the package root that holds ff9mapkit/


@pytest.fixture
def session(tmp_path):
    log = crashlog.start(tmp_path)
    assert log is not None
    yield log
    log.close()


def _text(log) -> str:
    return log.path.read_text(encoding="utf-8")


# ------------------------------------------------------------------------------- the crash itself
def test_a_native_crash_names_its_python_frame(tmp_path):
    """THE POINT OF THE FILE. A child process starts the log, then dies of a real fatal signal inside a
    named function. The file must hold that function and line, and must NOT hold the clean-exit line --
    its absence is how a reader tells a crash from a session that ended on its own."""
    child = textwrap.dedent(f"""
        import ctypes, faulthandler, os, sys
        sys.path.insert(0, {str(_KIT)!r})
        if os.name == "nt":            # no Windows Error Reporting dialog and no LocalDumps minidump
            ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
        from ff9mapkit.workspace import crashlog
        log = crashlog.start({str(tmp_path)!r})
        print(log.path, flush=True)

        def cancel_the_animation_browser():
            faulthandler._sigsegv()

        cancel_the_animation_browser()
    """)
    r = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, timeout=60)
    assert r.returncode != 0, (r.returncode, r.stdout, r.stderr)
    path = Path(r.stdout.strip().splitlines()[0])
    text = path.read_text(encoding="utf-8")
    assert "cancel_the_animation_browser" in text, text
    assert "Fatal Python error" in text or "Windows fatal exception" in text, text
    assert crashlog.CLEAN_EXIT not in text, text


# ------------------------------------------------------------------------------- the non-fatal sinks
def test_an_uncaught_error_lands_and_still_reaches_the_previous_hook(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(sys, "excepthook", lambda *a: seen.append(a[0]))
    log = crashlog.start(tmp_path)
    try:
        try:
            raise ValueError("a slot's uncaught error")
        except ValueError:
            sys.excepthook(*sys.exc_info())
    finally:
        log.close(0)
    text = _text(log)
    assert "unhandled exception (main thread)" in text and "a slot's uncaught error" in text, text
    assert seen == [ValueError]                            # a console run still prints it
    assert crashlog.CLEAN_EXIT + " (code 0)" in text       # it was survived: the closing line says so


def test_a_worker_threads_error_lands_with_the_threads_name(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(threading, "excepthook", lambda args: seen.append(args.thread.name))
    log = crashlog.start(tmp_path)

    def boom():
        raise RuntimeError("worker blew up")
    try:
        t = threading.Thread(target=boom, name="ff9-anim-frames")
        t.start()
        t.join()
    finally:
        log.close(0)
    text = _text(log)
    assert "thread ff9-anim-frames" in text and "worker blew up" in text, text
    assert seen == ["ff9-anim-frames"]                     # still handed on to the hook that was there


def test_a_package_warning_lands_and_a_console_still_prints_it(session, capsys, monkeypatch):
    """A handler on the ``ff9mapkit`` logger switches logging's lastResort off -- so without the pass-
    through a console run would silently stop printing the package's warnings. The app's situation is NO
    handler anywhere; pytest's own capture handler on the root would take the record instead (and then the
    pass-through rightly stays quiet), so the root is emptied to stand where the app stands."""
    monkeypatch.setattr(logging.getLogger(), "handlers", [])
    logging.getLogger("ff9mapkit.workspace.shell").warning("drift chip could not read %s", "x.toml")
    logging.getLogger("ff9mapkit.workspace.shell").info("an info line is not a log entry")
    text = _text(session)
    assert "drift chip could not read x.toml" in text, text
    assert "an info line" not in text
    assert "drift chip could not read x.toml" in capsys.readouterr().err


def test_a_quiet_session_leaves_no_file_and_puts_every_hook_back(tmp_path):
    import faulthandler

    def state():
        return (sys.excepthook, threading.excepthook, list(logging.getLogger("ff9mapkit").handlers),
                faulthandler.is_enabled())
    before = state()
    log = crashlog.start(tmp_path)
    assert log.path.exists() and sys.excepthook is not before[0] and faulthandler.is_enabled()
    assert log.close(0) is False
    assert not log.path.exists()                           # nothing to read -> nothing kept
    assert state() == before                               # pytest's own faulthandler stays on
    assert log.close(0) is False                           # idempotent (atexit runs it again)


# ------------------------------------------------------------------------------- the folder
def test_the_folder_keeps_only_the_newest_sessions(tmp_path):
    for i in range(6):
        p = tmp_path / f"{crashlog.PREFIX}2026120{i}-000000-1{crashlog.SUFFIX}"
        p.write_text("old", encoding="utf-8")
        os.utime(p, (1_000_000 + i, 1_000_000 + i))
    (tmp_path / "notes.txt").write_text("not ours", encoding="utf-8")
    log = crashlog.start(tmp_path, keep=4)                 # room for this one: 3 old + itself
    try:
        kept = crashlog.session_logs(tmp_path)
        assert len(kept) == 4 and kept[0] == log.path
        assert [p.name[len(crashlog.PREFIX):][:8] for p in kept[1:]] == ["20261205", "20261204", "20261203"]
        assert (tmp_path / "notes.txt").exists()           # only session logs are ever pruned
    finally:
        log.close()


def test_an_unwritable_folder_never_blocks_the_workspace(tmp_path):
    blocker = tmp_path / "logs"
    blocker.write_text("a FILE where the folder should be", encoding="utf-8")
    assert crashlog.start(blocker) is None


def test_the_default_folder_is_the_per_user_logs_seam_and_the_suite_pins_it():
    """``log_dir`` resolves through ``provision._user_dir("logs")`` -- and the root conftest pins that sub,
    so a test that starts a log without a folder still cannot write into the developer's real one."""
    real = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "ff9mapkit"
    assert crashlog.log_dir() == provision._user_dir("logs")
    assert real not in crashlog.log_dir().parents and crashlog.log_dir() != real / "logs"


# ------------------------------------------------------------------------------- the call site
def test_the_workspace_start_up_spends_it():
    """THE CALL-SITE LAW: the production start-up opens the log BEFORE Qt exists (a crash while the app
    builds is a crash too), skips it under --smoke, and closes it with the exit code after the loop."""
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from ff9mapkit.workspace import shell
    src = inspect.getsource(shell._main)
    start, qapp = src.find("crashlog.start()"), src.find("QApplication(")
    assert start != -1 and qapp != -1 and start < qapp, src[:400]
    assert "None if smoke else crashlog.start()" in src
    exec_at, close_at = src.find("app.exec()"), src.find("log.close(code)")
    assert exec_at != -1 and close_at > exec_at, src[-400:]

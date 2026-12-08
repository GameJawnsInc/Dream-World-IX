"""The Workspace's crash log -- one file per session, kept only when there is something to read.

The Workspace runs under ``pythonw``: ``sys.stderr`` is None, so a Python error that reaches the top of a
slot, a worker thread's exception and a ``logging`` warning all went NOWHERE, and a native crash (an access
violation in Qt or shiboken) left only Windows' own record -- an Application-log event and a minidump of
thread stacks, neither of which can name a Python line. The first such crash (cancelling the Cutscene
step's animation browser while a clip played) was traced only as far as "a dialog's list rows, during a
queued delete" for exactly that reason.

:func:`start` opens ``<logs>/workspace-<stamp>-<pid>.log`` and points four things at it:

* :mod:`faulthandler` -- on a fatal native error it writes every thread's PYTHON stack before the process
  dies. This is the part nothing else can do: it runs inside the crash.
* ``sys.excepthook`` -- an exception nothing caught (PySide reports a slot's error through it).
* ``threading.excepthook`` -- the same for a worker thread (the frame and thumbnail services).
* a WARNING handler on the ``ff9mapkit`` logger -- the package's ``_log.warning`` / ``_log.exception``
  lines, which their own docstrings admit reached nobody under pythonw.

Each sink still passes through to what was there before, so a console run prints exactly as it did.

A session that ends cleanly having written nothing past the header DELETES its file, and one that wrote
something gets a closing line saying it exited cleanly. So the folder holds only sessions worth reading,
and a file with no closing line is a session that did not end on its own: a crash (its traceback is
there) or a kill. The newest :data:`KEEP` files are kept; older ones go at the next start.

On Windows, ``faulthandler`` also writes a stack for an exception that something later HANDLED (it sees
the exception before the handler does). Such an entry in a file that ends with the clean-exit line was
survived; only a file without that line died there.

Never raises: a log that cannot be written must not stop the Workspace opening. Stdlib only -- no Qt --
so it is fenced headless (``tests/test_workspace_crashlog.py``), and every entry point takes its folder,
so no test reaches the real per-user one.
"""
from __future__ import annotations

import atexit
import datetime as _dt
import faulthandler
import logging
import os
import platform
import sys
import threading
import traceback
from pathlib import Path

#: Session logs kept (newest first); the rest are deleted when the next session starts.
KEEP = 20
PREFIX = "workspace-"
SUFFIX = ".log"
#: The closing line of a session that ended on its own. Its absence is the finding.
CLEAN_EXIT = "== clean exit"
_LOGGER = "ff9mapkit"


def log_dir() -> Path:
    """Where the session logs live: ``%LOCALAPPDATA%\\ff9mapkit\\logs`` on Windows (the same per-user home
    as prefs.json, one folder over). The suite's root conftest pins this sub like it pins ``config``."""
    from .. import provision
    return provision._user_dir("logs")


def session_logs(folder) -> list[Path]:
    """This folder's session logs, newest first."""
    try:
        logs = [p for p in Path(folder).glob(f"{PREFIX}*{SUFFIX}") if p.is_file()]
    except OSError:
        return []
    return sorted(logs, key=lambda p: (p.stat().st_mtime, p.name), reverse=True)


def prune(folder, keep: int = KEEP) -> list[Path]:
    """Delete all but the newest ``keep`` session logs; return what went. A file another Workspace still
    holds open cannot be deleted on Windows -- it is skipped, not an error."""
    gone = []
    for p in session_logs(folder)[max(0, keep):]:
        try:
            p.unlink()
            gone.append(p)
        except OSError:
            pass
    return gone


class _Sink(logging.Handler):
    """Writes a log record into the session file under the same lock as the hooks (two threads may log)."""

    def __init__(self, log):
        super().__init__(logging.WARNING)
        self._log = log
        self.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))

    def emit(self, record):
        try:
            self._log.write(f"== {record.levelname.lower()}", self.format(record))
            # PASS THROUGH: with no handler anywhere, logging printed the record on stderr through its
            # ``lastResort`` -- and merely attaching THIS handler switches that off. A console run must
            # still print what it printed before, so when nothing else would handle it, lastResort does.
            last = logging.lastResort
            if last is not None and sys.stderr is not None and record.levelno >= last.level \
                    and self._alone(record):
                last.handle(record)
        except Exception:                          # noqa: BLE001 -- a log line must never raise into the app
            pass

    def _alone(self, record) -> bool:
        """True when no other handler on the record's path would take it (the case lastResort covered)."""
        lg = logging.getLogger(record.name)
        while lg is not None:
            if any(h is not self for h in lg.handlers):
                return False
            if not lg.propagate:
                break
            lg = lg.parent
        return True


class CrashLog:
    """One session's log. :func:`start` builds it; :meth:`close` ends it (idempotent, also run at exit)."""

    def __init__(self, path: Path, fh, header_end: int):
        self.path = path
        self._fh = fh
        self._header_end = header_end
        self._lock = threading.Lock()
        self._closed = False
        self._prev_excepthook = None
        self._prev_thread_hook = None
        self._handler = None
        self._fault_was_on = False

    # -- the sinks --
    def write(self, title: str, body: str = "") -> None:
        """Append one stamped entry and flush it to disk at once (the next thing may be the crash)."""
        if self._closed:
            return
        stamp = _dt.datetime.now().strftime("%H:%M:%S")
        text = f"\n{title} at {stamp} ==\n" + (body if body.endswith("\n") or not body else body + "\n")
        with self._lock:
            try:
                self._fh.write(text)
                self._fh.flush()
            except (OSError, ValueError):
                pass

    def _excepthook(self, etype, value, tb):
        self.write("== unhandled exception (main thread)",
                   "".join(traceback.format_exception(etype, value, tb)))
        prev = self._prev_excepthook or sys.__excepthook__
        try:
            prev(etype, value, tb)
        except Exception:                          # noqa: BLE001 -- pythonw: no stderr to print to
            pass

    def _thread_hook(self, args):
        name = getattr(args.thread, "name", None) or "?"
        self.write(f"== unhandled exception (thread {name})",
                   "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))
        prev = self._prev_thread_hook or threading.__excepthook__
        try:
            prev(args)
        except Exception:                          # noqa: BLE001
            pass

    def _install(self):
        self._fault_was_on = faulthandler.is_enabled()     # pytest's own, or ``-X faulthandler``
        faulthandler.enable(file=self._fh, all_threads=True)
        self._prev_excepthook, sys.excepthook = sys.excepthook, self._excepthook
        self._prev_thread_hook, threading.excepthook = threading.excepthook, self._thread_hook
        self._handler = _Sink(self)
        logging.getLogger(_LOGGER).addHandler(self._handler)

    # -- the end --
    def close(self, code=None) -> bool:
        """End the session: unhook, then DELETE the file if nothing was written past the header, else add
        the clean-exit line. Returns True when the file was kept. Hooks something else installed after
        ours are left alone (only our own are put back)."""
        if self._closed:
            return self.path.exists()
        if self._handler is not None:
            logging.getLogger(_LOGGER).removeHandler(self._handler)
        if sys.excepthook == self._excepthook:
            sys.excepthook = self._prev_excepthook or sys.__excepthook__
        if threading.excepthook == self._thread_hook:
            threading.excepthook = self._prev_thread_hook or threading.__excepthook__
        try:
            if self._fault_was_on and sys.__stderr__ is not None:
                # it was on before ours (its file is not knowable): back on, on the process's own stderr
                faulthandler.enable(file=sys.__stderr__, all_threads=True)
            else:
                faulthandler.disable()
        except Exception:                          # noqa: BLE001
            pass
        with self._lock:
            try:
                self._fh.flush()
                wrote = self._fh.tell() > self._header_end
            except (OSError, ValueError):
                wrote = True                       # cannot tell: keep it
        if wrote:
            self.write(CLEAN_EXIT + (f" (code {code})" if code is not None else ""))
        self._closed = True
        try:
            self._fh.close()
        except OSError:
            pass
        if not wrote:
            try:
                self.path.unlink()
            except OSError:
                pass
            return False
        return True


def _header() -> str:
    try:
        import PySide6
        pyside = PySide6.__version__
    except Exception:                              # noqa: BLE001
        pyside = "not loaded"
    try:
        from .. import __version__ as kit
    except Exception:                              # noqa: BLE001
        kit = "?"
    pkg = Path(__file__).resolve().parents[1]
    return (f"Dream World IX Workspace session log\n"
            f"started   {_dt.datetime.now().isoformat(timespec='seconds')}  (pid {os.getpid()})\n"
            f"kit       {kit}  from {pkg}\n"
            f"python    {platform.python_version()}  {sys.executable}\n"
            f"pyside6   {pyside}\n"
            f"os        {platform.platform()}\n"
            # never the marker itself: a reader grepping for it must find only the closing line
            "This file is deleted when the session ends cleanly with nothing to report. A session that\n"
            "ends on its own closes with a 'clean exit' line; a file without one did not.\n")


def start(folder=None, *, keep: int = KEEP) -> "CrashLog | None":
    """Open this session's log in ``folder`` (default :func:`log_dir`), prune older ones to make room,
    and hook the four sinks. Returns the :class:`CrashLog`, or None when the folder cannot be written."""
    folder = Path(folder) if folder is not None else log_dir()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        prune(folder, keep - 1)                    # room for this one
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = folder / f"{PREFIX}{stamp}-{os.getpid()}{SUFFIX}"
        fh = open(path, "w", encoding="utf-8", errors="backslashreplace")
        fh.write(_header())
        fh.flush()
        log = CrashLog(path, fh, fh.tell())
        log._install()
    except Exception:                              # noqa: BLE001 -- never block the Workspace opening
        return None
    atexit.register(log.close)
    return log

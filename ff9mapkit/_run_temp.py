"""One temp folder per test run, emptied when the run ends (a pytest plugin the conftest beside it installs).

The suite makes its fake game installs with a bare ``tempfile.mkdtemp()``, and so do the child processes it spawns.
Nothing removed them: by 2026-12-21 they were 148,000 folders and 133 GB of a developer's Temp. Rather than ask every
call site to clean up (a law in a docstring), the run's TEMP itself is a folder of its own:

    <temp>/ff9t-xxxxxxxx/            one per run: tempfile.tempdir and TEMP/TMP point here, so children land here too
    <temp>/ff9t-xxxxxxxx/gw3-xxxx/   one per xdist worker, inside the run's

At the end of the run everything in it goes, except what the test FILES that failed made: their folders stay where they
were, with ``KEPT.txt`` beside them, and the run's last lines say where. A file is the unit, not a test, because a
module fixture's game is made during the file's first test and read by all of them. What is kept (and what a killed run
never got to remove) goes at the end of the first run after ``KEEP_DAYS``.

``tmp_path`` is untouched: pytest keeps its own folders (the last three runs) in ``pytest-of-<user>``, where it always
did. Fences: ``tests/test_run_temp.py``.
"""
from __future__ import annotations

import os
import re
import shutil
import stat
import sys
import tempfile
import time
from pathlib import Path

import pytest

PREFIX = "ff9t-"                    # short: a fake install nests deep, and Windows still counts to 260
KEEP_DAYS = 3
NOTE = "KEPT.txt"
#: a cache the kit keeps in the temp folder and that is slow to make (sound.py: one read of a 590 MB file). Copied in,
#: so a run on a machine that has it does not read that file once per worker.
CARRIED = "ff9mapkit-sndcache"
_RUN_DIR = re.compile(re.escape(PREFIX) + r"[a-z0-9_]{8}")
_PYTEST_ROOT = "PYTEST_DEBUG_TEMPROOT"      # where pytest puts pytest-of-<user>; its default is the temp folder


def _temp_vars() -> tuple:
    """The variables a child process reads its temp folder from. On Windows TMPDIR outranks the other two, so one that
    is set must move as well."""
    if os.name != "nt":
        return ("TMPDIR",)
    return ("TEMP", "TMP", "TMPDIR") if "TMPDIR" in os.environ else ("TEMP", "TMP")


def remove(path) -> None:
    """Delete a file or a whole tree, read-only files included. What another process still holds open stays (Windows);
    the run's last sweep, or a later run's :func:`prune`, takes it."""
    def writable_then_again(fn, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            fn(p)
        except OSError:
            pass

    path = Path(path)
    if path.is_dir() and not path.is_symlink():
        hook = {"onexc" if sys.version_info >= (3, 12) else "onerror": writable_then_again}
        shutil.rmtree(path, **hook)
    else:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            writable_then_again(os.unlink, path, None)


def prune(home, now=None) -> None:
    """Remove the run folders in ``home`` that are older than ``KEEP_DAYS``: kept failures, and killed runs."""
    cut = (time.time() if now is None else now) - KEEP_DAYS * 86400
    for d in Path(home).glob(PREFIX + "*"):
        try:
            if _RUN_DIR.fullmatch(d.name) and d.is_dir() and d.stat().st_mtime < cut:
                remove(d)
        except OSError:                                 # another run is removing it as well
            pass


class RunTemp:
    def __init__(self, config):
        self.config = config
        self.worker = getattr(config, "workerinput", {}).get("workerid")
        self.home = Path(tempfile.gettempdir())         # a worker inherits the run's folder: its own goes inside it
        self._was = {k: os.environ.get(k) for k in (*_temp_vars(), _PYTEST_ROOT)}
        self._was_tempdir = tempfile.tempdir
        self.root = Path(tempfile.mkdtemp(prefix=f"{self.worker}-" if self.worker else PREFIX, dir=self.home))
        if (self.home / CARRIED).is_dir():
            shutil.copytree(self.home / CARRIED, self.root / CARRIED)
        os.environ.setdefault(_PYTEST_ROOT, str(self.home))
        for k in _temp_vars():
            os.environ[k] = str(self.root)
        tempfile.tempdir = str(self.root)
        self._seen = set(os.listdir(self.root))
        self._made: dict = {}                           # test file -> the names its tests made in the root
        self._failed: set = set()                       # test files
        self._finished: list = []                       # the xdist workers' own accounts (the controller only)
        self._crashed: list = []                        # worker ids
        self.kept: list = []                            # folders that stay

    # -- whose folder is it --
    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item, nextitem):
        try:
            return (yield)
        finally:
            now = set(os.listdir(self.root))
            self._made.setdefault(item.nodeid.split("::")[0], set()).update(now - self._seen)
            self._seen = now

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self._failed.add(report.nodeid.split("::")[0])

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node, error):
        """xdist: a worker is done. One that died never said what it was doing, so its whole folder is the evidence."""
        account = getattr(node, "workeroutput", {}).get("ff9_run_temp")
        if error:
            self._crashed.append(node.gateway.id)
        elif account:
            self._finished.append(account)

    # -- the end of the run --
    @pytest.hookimpl(trylast=True)                      # after the last fixture's teardown, and after xdist's workers
    def pytest_sessionfinish(self):
        """Empty the folder. A WORKER does it here and not in unconfigure: xdist waits for this hook, then gives the
        process ten seconds to live. The controller comes after them and takes what they could not."""
        keep = {n: f for f in sorted(self._failed) for n in self._made.get(f, ())}
        self._empty(self.root, keep)
        if self.worker:
            self.config.workeroutput["ff9_run_temp"] = {"root": str(self.root), "keep": keep}

    def _empty(self, root: Path, keep: dict) -> None:
        """Remove everything in ``root`` but the names in ``keep`` (name -> the test file that made it), and in the
        controller's the folders of workers that kept something or crashed."""
        for account in self._finished:
            sub = Path(account["root"])
            if sub.parent == root and account["keep"]:
                self._sweep(sub, account["keep"])
        stay = {p.parent.name for p in self.kept}
        stay |= {n for n in os.listdir(root) for w in self._crashed if n.startswith(f"{w}-")}
        self.kept += [root / n for n in stay if n.split("-")[0] in self._crashed]
        self._sweep(root, keep, stay)

    def _sweep(self, root: Path, keep: dict, stay=()) -> None:
        for name in os.listdir(root):
            if name not in keep and name not in stay and name != NOTE:
                remove(root / name)
        here = sorted(n for n in keep if (root / n).exists())
        if here:
            self.kept += [root / n for n in here]
            (root / NOTE).write_text("".join(f"{n}  {keep[n]}\n" for n in here), encoding="utf-8")

    def pytest_terminal_summary(self, terminalreporter):
        if self.kept:
            n = len(self.kept)
            terminalreporter.write_line(
                f"temp: {n} folder{'s' if n != 1 else ''} of the test files that failed kept in {self.root} "
                f"(for {KEEP_DAYS} days; {NOTE} says whose)")

    def pytest_unconfigure(self):
        for k, v in self._was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        tempfile.tempdir = self._was_tempdir
        if not self.kept:
            remove(self.root)
        if not self.worker:
            prune(self.home)


def install(config) -> RunTemp:
    """Point this process's temp folder at the run's own. First thing in ``pytest_configure``: what is made before it
    lands in the real one."""
    plugin = RunTemp(config)
    config.pluginmanager.register(plugin, "ff9-run-temp")
    return plugin

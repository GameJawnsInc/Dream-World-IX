"""A carry card's job runner on ``QProcess`` -- a TEST AND LAB helper, not the Workspace's.

The World tab's cards and its recipe bar run their jobs through ``workspace.worldforest.JobRunner`` (the process
started and waited for on a worker thread: a ``QProcess.start`` on the window's thread froze it 0.5-1.2 s in bursts,
PERF.md tier 2). This runner keeps the same contract -- ``start(argv, cwd, done)``, ``kill``, ``busy``, ``wait`` -- on
one ``QProcess`` per job, for the fences that hold that contract and for the overworld-editor labs and perf probes
(``studies/overworld-editor``) that drive the real subprocess jobs. It lived in ``worldforest`` with no production
caller (GUI audit, the dead-code row); it lives here now so the shipped package carries only what the app runs.

Labs put the kit root (``<repo>/ff9mapkit``) first on ``sys.path`` and import it as ``tests._qprocess_runner``; the
fences import it relatively."""
from __future__ import annotations

from PySide6.QtCore import QProcess


class QProcessRunner:
    """One ``QProcess`` per job, stdout and stderr merged, ``done(code, text)`` on exit."""

    def __init__(self):
        self.proc = None
        self._failed = None

    def start(self, argv, cwd, done):
        self.kill()
        proc = QProcess()
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.setWorkingDirectory(str(cwd))
        out = []

        def read():
            out.append(bytes(proc.readAllStandardOutput()).decode("utf-8", "replace"))

        def fin(code, _status):
            if self.proc is proc:
                self.proc = None
            read()
            done(code, "".join(out))

        def failed(err):
            # no finished signal comes for a start that failed: the job ends here, as a failed one (it stayed busy,
            # and a card's write never ended: review of the C19 fixes, round 5)
            if err == QProcess.ProcessError.FailedToStart and self.proc is proc:
                self.proc = None
                done(-1, f"the job could not start: {proc.errorString()}")

        proc.readyReadStandardOutput.connect(read)
        proc.finished.connect(fin)
        proc.errorOccurred.connect(failed)
        self.proc = proc
        self._failed = failed
        proc.start(str(argv[0]), [str(a) for a in argv[1:]])

    def kill(self):
        proc, self.proc = self.proc, None
        if proc is not None and proc.state() != QProcess.ProcessState.NotRunning:
            proc.finished.disconnect()
            proc.kill()
            proc.waitForFinished(2000)

    def busy(self):
        return self.proc is not None

    def wait(self, msecs=120000) -> bool:
        """Block until the running job ends and its ``done`` has run. True when it ended; ``done`` may have started
        the next job, so ``busy()`` after it says nothing about this one."""
        proc = self.proc
        if proc is None:
            return True
        ended = bool(proc.waitForFinished(msecs))
        not_started = (self.proc is proc and proc.state() == QProcess.ProcessState.NotRunning
                       and proc.error() == QProcess.ProcessError.FailedToStart)
        if not_started:
            self._failed(QProcess.ProcessError.FailedToStart)    # (its errorOccurred not delivered yet)
        return ended or proc.state() == QProcess.ProcessState.NotRunning

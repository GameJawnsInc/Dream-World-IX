"""The Setup & Health dialog -- the Workspace's onboarding front door.

Renders :mod:`..health`'s report as colored rows and wires the three setup actions: Locate game…
(pick + validate + persist the install path, in-process), Run setup (the full ``ff9mapkit setup``
pipeline -- detect, remember, extract templates, engine report -- streamed into the dialog's own
console via its own QProcess, so it works even while the shell's job runner is busy), and Install
engine patches… (confirm-first: ``setup --install-engine <zip>``, which backs up the live DLLs).

Everything degrades: on a machine with no game install the report says exactly what's wrong and the
buttons stay usable.
"""

from __future__ import annotations

import html as _html
import math
import sys
from pathlib import Path

import codecs

from PySide6.QtCore import QProcess, QProcessEnvironment, QSize, Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .. import health
from . import widgets

_GLYPH = {"ok": "✓", "warn": "⚠", "bad": "✕"}

#: The console's FLOOR, in lines of its own font. It used to be a fixed 180px, which could not give height
#: back: on a short screen (1920x1080 at 150%) the dialog was clamped and the HEALTH REPORT was squeezed
#: instead -- its wrapped advice (the Memoria engine row's, the one that says what forked fields need) was
#: clipped. Now the console holds these lines at least and takes every spare pixel (stretch), and the
#: report keeps its full height whenever the room allows; when it does not, the report scrolls.
CONSOLE_LINES = 4
#: The console's height when the screen has the room, in the same lines (the old 180px at 100% text): the
#: dialog OPENS with the console this tall when the report and the floor leave the room for it.
CONSOLE_ROOM_LINES = 10
#: The report never shows fewer lines than this, however short the room (it scrolls the rest).
REPORT_MIN_LINES = 2
#: The argv marker of the one step that must not be stopped partway (see closeEvent).
_ENGINE_FLAG = "--install-engine"


class _Console(QPlainTextEdit):
    """The setup console. Its size HINT is its floor (``CONSOLE_LINES``, set by ``_fit``): Qt's own hint for a
    text box is a constant 192px, and a layout short of room takes height EQUALLY from every item above its
    minimum -- the console would have kept growing at the report's expense. Spare height still reaches it,
    through its stretch."""

    def sizeHint(self):                                # noqa: N802 (Qt override)
        return QSize(super().sizeHint().width(), self.minimumHeight())

    def minimumSizeHint(self):                         # noqa: N802 (Qt override)
        # the layout's hint is sizeHint EXPANDED TO this one, and a scroll area's is its scroll bar's
        # length (~140px): the floor in lines must be the whole story, or the hint is that bar again
        return QSize(super().minimumSizeHint().width(), self.minimumHeight())


class _ReportArea(QScrollArea):
    """The health report's scroll area. Its size hint is the report's height AT THE WIDTH IT IS GIVEN
    (``want``, measured by ``_fit``), not QScrollArea's guess (its widget's width-less hint -- a wrapped label
    guesses its own width -- capped at 24 lines)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.want = 0

    def sizeHint(self):                                # noqa: N802 (Qt override)
        return QSize(super().sizeHint().width(), self.want)

    def minimumSizeHint(self):                         # noqa: N802 (Qt override)
        # (the layout's hint is the size hint expanded to THIS: the scroll bars' own minimum would
        # otherwise be counted in the room the report is measured against)
        return QSize(super().minimumSizeHint().width(), self.minimumHeight())


class SetupHealthDialog(QDialog):
    """Health report + setup actions. ``kit_cwd`` = where ``py -m ff9mapkit`` resolves the local
    package (the shell's KIT); ``on_change`` (optional) fires after anything that may have changed
    the environment (config saved / setup ran), so the shell can refresh its Home banner."""

    def __init__(self, parent, pal, *, kit_cwd, on_change=None):
        super().__init__(parent)
        self.pal = pal
        self.kit_cwd = str(kit_cwd)
        self.on_change = on_change
        self.proc = None
        self.setWindowTitle("Setup & Health")
        v = QVBoxLayout(self)
        intro = QLabel("Everything the kit needs, checked live. Fix the red rows first; amber rows "
                       "limit specific features (the advice says which).")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color:{pal['muted']};")
        v.addWidget(intro)

        self.grid_host = QWidget()
        # The report SCROLLS when the room cannot hold it (a short screen at a large text size): a squeezed
        # word-wrapped label does not shrink, it clips -- that was the Memoria advice going missing.
        self.report = _ReportArea()
        self.report.setWidgetResizable(True)
        self.report.setFrameShape(QFrame.Shape.NoFrame)
        self.report.setAccessibleName("Health report")
        self.report.setWidget(self.grid_host)
        v.addWidget(self.report)
        self._grid = None

        row = QHBoxLayout()
        self.locate_btn = QPushButton("Locate game…")
        self.locate_btn.setToolTip("Point the kit at your FF9 install folder (saved to ~/.ff9mapkit.toml "
                                   "— every command resolves it from there).")
        self.locate_btn.clicked.connect(self.on_locate)
        self.setup_btn = QPushButton("Run setup")
        self.setup_btn.setObjectName("accent")
        self.setup_btn.setToolTip("The full first-run pipeline: detect the install, remember it, extract "
                                  "the base templates (~1–2 min, once), and report the Memoria engine. "
                                  "Non-destructive; safe to re-run.")
        self.setup_btn.clicked.connect(self.on_setup)
        self.engine_btn = QPushButton("Install engine patches…")
        self.engine_btn.setToolTip("Install the dwix-custom-memoria engine bundle (needed by FORKED fields). "
                                   "Backs up the live DLLs first — reversible. Needs Memoria installed.")
        self.engine_btn.clicked.connect(self.on_engine)
        self.recheck_btn = QPushButton("Re-check")
        self.recheck_btn.clicked.connect(self.refresh)
        for b in (self.locate_btn, self.setup_btn, self.engine_btn, self.recheck_btn):
            row.addWidget(b)
        row.addStretch(1)
        v.addLayout(row)

        self.console = _Console()
        self.console.setReadOnly(True)
        self.console.setPlaceholderText("Setup output streams here.")
        self.console.setAccessibleName("Setup output")
        v.addWidget(self.console, 1)                   # a floor in lines (_fit) + every spare pixel
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.close)              # via closeEvent -> the running-process guard applies
        close_row.addWidget(close)
        v.addLayout(close_row)
        self._step = ""                                # the running step's kind ("" = none running)
        self.refresh()                                 # builds the report, then fits the dialog to it

    # ---- the report ----
    def refresh(self):
        if self._grid is not None:
            # Detach NOW, then deleteLater. deleteLater alone is not enough: a deferred delete queued
            # OUTSIDE the dialog's exec() (e.g. the shell refreshing before exec) only processes when
            # that OUTER event-loop level resumes -- i.e. after the dialog closes -- so the stale grid
            # would render doubled under the new one for the dialog's whole lifetime.
            self._grid.setParent(None)
            self._grid.deleteLater()
        self._grid = QWidget(self.grid_host)
        g = QGridLayout(self._grid)
        g.setContentsMargins(0, 4, 0, 4)
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(6)
        col = {"ok": self.pal["success"], "warn": self.pal["warn"], "bad": self.pal["error"]}
        rows = health.health_report(start=self.kit_cwd)    # the checkout's pin, not the launch CWD's
        for i, r in enumerate(rows):
            mark = QLabel(_GLYPH.get(r["level"], "·"))
            mark.setStyleSheet(f"color:{col.get(r['level'], self.pal['muted'])};font-weight:700;")
            lab = QLabel(r["label"])
            lab.setStyleSheet("font-weight:600;")
            val = QLabel(_html.escape(r["value"])                       # raw exception text / user paths --
                         + (f'   <span style="color:{self.pal["muted"]};">{_html.escape(r["advice"])}</span>'
                            if r["advice"] else ""))                    # never markup
            val.setTextFormat(Qt.TextFormat.RichText)
            val.setWordWrap(True)
            g.addWidget(mark, i, 0)
            g.addWidget(lab, i, 1)
            g.addWidget(val, i, 2)
        g.setColumnStretch(2, 1)
        lay = self.grid_host.layout()
        if lay is None:
            lay = QVBoxLayout(self.grid_host)
            lay.setContentsMargins(0, 0, 0, 0)
        # top-aligned: a report shorter than its area (the user widened the dialog) keeps its rows together
        lay.addWidget(self._grid, 0, Qt.AlignmentFlag.AlignTop)
        # A child added to a VISIBLE host is shown by a QUEUED call, so until then the layout counts it as
        # empty -- a Re-check measured a zero-height report and scrolled three rows in a tall window.
        self._grid.show()
        self._worst = health.worst_level(rows)
        self._fit()                                    # THE CALL-SITE LAW: a new report is a new height

    # ---- size ----
    def _room_height(self) -> int:
        """The tallest this dialog may be: the share of the screen ``widgets.fit_dialog`` allows a modal
        (85% of the available height). A method, so the short-screen snap and the fence can pin it."""
        screen = self.screen() or QApplication.primaryScreen()
        return int(screen.availableGeometry().height() * 0.85) if screen is not None else 3000

    def _fit(self):
        """Size the dialog from its CONTENT, every time the report changes (Re-check, a finished step, each
        reopen -- the shell reuses one instance). The width comes from ``fit_dialog`` (114 characters of the
        body font, so it hears the text dial) whenever the dialog is not on screen; the HEIGHT is measured
        here, because the report is word-wrapped text whose height depends on that width:

        * the console asks for ``CONSOLE_LINES`` of its own font, never a px constant;
        * the report gets its whole height at the width it will have when the room holds it beside that
          console, and the room left over when it does not (it scrolls then, ``REPORT_MIN_LINES`` at least);
        * on screen, the dialog only grows -- a Re-check never undoes the user's own resize."""
        if not self.isVisible():
            widgets.fit_dialog(self, ch=114)           # was setMinimumWidth(680): the same width at 100%,
            #                                            but a width that can hear the text dial
        self.ensurePolished()
        lay = self.layout()
        m = lay.contentsMargins()
        fm = QFontMetricsF(self.console.font())
        self.console.setMinimumHeight(math.ceil(
            fm.lineSpacing() * CONSOLE_LINES + 2 * self.console.document().documentMargin()
            + 2 * self.console.frameWidth()))
        self.console.updateGeometry()
        # never narrower than the report's longest unbreakable run (a long path): the scroll area would
        # otherwise hide it behind a horizontal bar instead of widening the dialog, as the bare grid did
        frame = 2 * self.report.frameWidth()
        self.report.setMinimumWidth(self.grid_host.minimumSizeHint().width() + frame
                                    + self.report.verticalScrollBar().sizeHint().width())
        width = max(self.width(), self.minimumWidth(), self.report.minimumWidth() + m.left() + m.right())
        inner = width - m.left() - m.right() - frame
        host = self.grid_host
        want = (host.heightForWidth(inner) if host.hasHeightForWidth() else host.sizeHint().height()) + frame
        # everything else at this width, with the report at zero
        self.report.want = 0
        self.report.setMinimumHeight(0)
        self.report.updateGeometry()
        lay.invalidate()
        rest = lay.heightForWidth(width) if lay.hasHeightForWidth() else lay.sizeHint().height()
        room = self._room_height()
        least = min(want, math.ceil(QFontMetricsF(self.font()).lineSpacing() * REPORT_MIN_LINES) + frame)
        shown = max(least, min(want, room - rest))
        self.report.want = want
        self.report.setMinimumHeight(shown)
        self.report.updateGeometry()
        lay.invalidate()
        # what the room has left after the report goes to the console (its stretch), up to its room lines
        spare = math.ceil(fm.lineSpacing() * (CONSOLE_ROOM_LINES - CONSOLE_LINES))
        height = rest + shown + max(0, min(spare, room - rest - shown))
        if self.isVisible():
            height = max(height, self.height())
        self.resize(width, height)

    # ---- actions ----
    def on_locate(self):
        d = QFileDialog.getExistingDirectory(self, "Your FINAL FANTASY IX install folder")
        if not d:
            return
        from .. import config
        if not config._is_ff9_root(Path(d)):
            QMessageBox.warning(self, "Not an FF9 install",
                                f"{d}\n\ndoesn't look like the FF9 Steam/GOG folder (needs "
                                "FF9_Launcher.exe + StreamingAssets + FF9_Data/Managed). The Microsoft "
                                "Store build isn't supported.")
            return
        p = config.save_game_path(d)
        self.console.appendPlainText(f"Saved game path to {p}")
        self.refresh()
        if self.on_change:
            self.on_change()

    def _busy(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning

    def _run(self, argv, headline):
        if self._busy():
            QMessageBox.information(self, "Busy", "A setup step is already running.")
            return
        self.console.appendPlainText(f"$ {' '.join(argv[1:])}")
        for b in (self.locate_btn, self.setup_btn, self.engine_btn, self.recheck_btn):
            b.setEnabled(False)
        self._running = True
        # keyed on the ARGV, not on which button started it: any run that installs the engine is protected
        self._step = _ENGINE_FLAG if _ENGINE_FLAG in [str(a) for a in argv] else "setup"
        self.proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()   # the child writes UTF-8, as the main job loop's does:
        env.insert("PYTHONIOENCODING", "utf-8")         # a cp1252 child mangled an accented profile path
        env.insert("PYTHONUNBUFFERED", "1")
        self.proc.setProcessEnvironment(env)
        self._dec = codecs.getincrementaldecoder("utf-8")("replace")   # a read may end mid-character
        self.proc.setProgram(argv[0])
        self.proc.setArguments([str(a) for a in argv[1:]])
        self.proc.setWorkingDirectory(self.kit_cwd)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._drain)
        self.proc.finished.connect(lambda code, _st: self._done(code, headline))
        # finished is NOT emitted on FailedToStart -- without this the buttons stay dead forever
        self.proc.errorOccurred.connect(
            lambda err: self._done(-1, f"{headline} (process error: {err.name})")
            if err == QProcess.ProcessError.FailedToStart else None)
        self.proc.start()

    def _drain(self):
        text = self._dec.decode(bytes(self.proc.readAllStandardOutput())).rstrip()
        if text:
            self.console.appendPlainText(text)

    def _done(self, code, headline):
        if not getattr(self, "_running", False):       # double-fire guard (errorOccurred + finished on crash)
            return
        self._running = False
        self._step = ""
        for b in (self.locate_btn, self.setup_btn, self.engine_btn, self.recheck_btn):
            b.setEnabled(True)
        self.console.appendPlainText(f"— {headline}: {'done' if code == 0 else f'exit {code} (see above)'}")
        self.refresh()
        if self.on_change:
            self.on_change()

    def closeEvent(self, event):                       # noqa: N802 (Qt override)
        """Closing mid-run must not silently orphan the process (it looks cancelled but keeps writing —
        and an app exit would then KILL it mid-write, worst case during an engine-DLL install).

        The ENGINE INSTALL is never offered a stop: it copies the patched DLLs into the game one after
        another, and a kill partway leaves a mix of old and new DLLs the game may not start on. So Close
        says why it waits, and the dialog stays open until the step ends by itself."""
        if self._busy():
            if self._step == _ENGINE_FLAG:
                self._tell("Engine install still running",
                           "The patched Memoria DLLs are being copied into your game right now. Stopping "
                           "partway could leave a mix of old and new DLLs, and the game might not start.\n\n"
                           "This window stays open until the install finishes.")
                event.ignore()
                return
            if not self._ask("Setup is still running",
                             "A setup step is still running.\n\nStop it? (No keeps this dialog open until it "
                             "finishes.)"):
                event.ignore()
                return
            self.proc.kill()
            self.proc.waitForFinished(3000)
        event.accept()

    # ---- prompts: INSTANCE seams (a static QMessageBox execs in C++, past any test's patch) ----
    def _ask(self, title, text) -> bool:
        return QMessageBox.question(self, title, text) == QMessageBox.StandardButton.Yes

    def _tell(self, title, text) -> None:
        QMessageBox.information(self, title, text)

    def reject(self):                                  # Esc / the Close button route through closeEvent
        self.close()

    def on_setup(self):
        self._run([sys.executable, "-m", "ff9mapkit", "setup"], "Setup")

    def on_engine(self):
        f, _ = QFileDialog.getOpenFileName(self, "The engine bundle zip (dwix-custom-memoria-*.zip)",
                                           "", "Engine bundle (*.zip)")
        if not f:
            return
        if QMessageBox.question(
                self, "Install engine patches",
                "Install the patched Memoria DLLs into your game (x64 + x86 Managed)?\n\n"
                "The live DLLs are backed up first (dwix-engine-backups/<timestamp>/) — reversible. "
                "Needed for FORKED fields and for co-op; novel fields run on stock Memoria.",
        ) != QMessageBox.StandardButton.Yes:
            return
        self._run([sys.executable, "-m", "ff9mapkit", "setup", "--install-engine", f], "Engine install")

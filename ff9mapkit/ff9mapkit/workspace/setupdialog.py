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

from PySide6.QtCore import QProcess, QProcessEnvironment, QRect, QSize, Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .. import health
from . import icons, widgets

#: Each health level's MARK beside its row: ``(icon, the palette hue that tints it, the word a screen reader says
#: for it)``. An SVG status icon (icons.py's alert-* set: a distinct SHAPE per level, so the level is never carried
#: by colour alone), never a text glyph -- the warn row's '⚠' (U+26A0) fell to the Windows colour-emoji face
#: natively and painted a multicoloured triangle that ignored the hue it was given (the house rule: no emoji glyphs
#: in the GUI). A mark is a GRAPHIC, so it keeps the CANONICAL status hue: its floor is 3.0, which every one clears
#: on the dialog's bg in all 8 palettes; the row's label and value carry the words, in text inks. Fenced by
#: tests/test_workspace_status_ink_b9.py (the mark's pixmap IS the icon in its hue; the hue on the painted ground).
_MARK = {"ok": ("alert-ok", "success", "OK"), "warn": ("alert-warn", "warn", "Warning"),
         "bad": ("alert-error", "error", "Problem")}
_MARK_OTHER = ("alert-info", "muted", "Note")     # a level health.py does not write today
#: The mark's size in lines of its row's own font: 16 px at the 100% body rung, and it follows the text dial.
_MARK_LINES = 0.85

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
    """The setup console. Its size HINT is its floor (``CONSOLE_LINES``, set by ``_fit``), for two reasons:

    * the dialog OPENS with the console ``CONSOLE_ROOM_LINES`` tall: ``_fit`` measures everything else at its
      hint and adds the spare lines, so a hint of Qt's own (a constant ~192px for a text box, more at 150%)
      opened the console at that constant PLUS the spare lines;
    * when the dialog is made shorter, the console gives back its extra lines FIRST and the report keeps its
      height (a layout short of room takes height from the items above their hints, and the console's hint is
      its floor) -- then the report scrolls. Spare height still reaches the console, through its stretch."""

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
        self._land_at = None
        self.verticalScrollBar().rangeChanged.connect(self._land)

    def sizeHint(self):                                # noqa: N802 (Qt override)
        return QSize(super().sizeHint().width(), self.want)

    def minimumSizeHint(self):                         # noqa: N802 (Qt override)
        # (the layout's hint is the size hint expanded to THIS: the scroll bars' own minimum would
        # otherwise be counted in the room the report is measured against)
        return QSize(super().minimumSizeHint().width(), self.minimumHeight())

    def land(self, y):
        """Scroll to ``y`` as soon as the scroll range reaches it (``None``: leave the scroll alone). ``_fit``
        runs BEFORE the dialog is laid out -- on open the range is still the empty report's -- so the scroll
        lands when a layout makes it possible, not when it is asked for."""
        self._land_at = y
        self._land()

    def _land(self, *_range):
        bar = self.verticalScrollBar()
        if self._land_at is not None and bar.maximum() >= self._land_at:
            bar.setValue(self._land_at)
            self._land_at = None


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
        intro = QLabel("Everything the kit needs, checked now. Fix red rows first; an amber row only "
                       "limits some features (its note says which).")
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
        self.setup_btn.setToolTip("Finds your install, remembers it, copies the base templates (~1–2 min, "
                                  "once) and checks the Memoria engine. Changes nothing in the game; "
                                  "safe to re-run.")
        self.setup_btn.clicked.connect(self.on_setup)
        self.engine_btn = QPushButton("Install engine patches…")
        self.engine_btn.setToolTip("Installs the Dream World IX engine, needed to play forks of real fields "
                                   "and co-op. Backs up the game's engine files first, so it can be undone. "
                                   "Needs Memoria installed.")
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
        self._fitted = False                           # fit_dialog has given the dialog its width (once)
        self._sized = QSize()                          # the size _fit last gave it (else: the user resized it)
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
        rows = health.health_report(start=self.kit_cwd)    # the checkout's pin, not the launch CWD's
        marks = []
        for i, r in enumerate(rows):
            icon, hue, word = _MARK.get(r["level"], _MARK_OTHER)
            mark = QLabel()                                # an icon, drawn below once its font is known
            mark.setAccessibleName(word)
            marks.append((mark, icon, hue))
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
        # The marks are sized from the row's font AS THE SHEET SETS IT (the text dial's body rung), so the grid is
        # polished first: an unpolished label still holds the default font, whatever the dial says.
        self._grid.ensurePolished()
        for mark, icon, hue in marks:
            px = max(1, round(QFontMetricsF(mark.font()).height() * _MARK_LINES))
            icons.set_label_icon(mark, icon, self.pal[hue], px)   # at the label's own screen ratio
        # A child added to a VISIBLE host is shown by a QUEUED call, so until then the layout counts it as
        # empty -- a Re-check measured a zero-height report and scrolled three rows in a tall window.
        self._grid.show()
        self._worst = health.worst_level(rows)
        self._levels = [r["level"] for r in rows]      # (grid row i is report row i)
        self._fit()                                    # THE CALL-SITE LAW: a new report is a new height

    # ---- size ----
    def _room_height(self) -> int:
        """The tallest this dialog may be: the share of the screen ``widgets.fit_dialog`` allows a modal (read
        from widgets, never a second copy of the number). A method, so the short-screen snap and the fence can
        pin it."""
        return widgets.modal_room_height(self)

    def _grid_height(self, width) -> int:
        g = self._grid
        return g.heightForWidth(width) if g.hasHeightForWidth() else g.sizeHint().height()

    def _fit(self):
        """Size the dialog from its CONTENT, every time the report changes (Re-check, a finished step, each
        reopen -- the shell reuses one instance). The width comes from ``fit_dialog`` (114 characters of the
        body font, so it hears the text dial) on the first fit; the HEIGHT is measured here, because the
        report is word-wrapped text whose height depends on that width:

        * the console asks for ``CONSOLE_LINES`` of its own font, never a px constant;
        * the report gets its whole height at the width it will have when the room holds it beside that
          console; when it does not, the report SCROLLS, and shows WHOLE ROWS only (``_window``) -- a row cut
          at the viewport's edge reads as clipped text, which is what the Memoria advice looked like;
        * a size the USER gave the dialog is never undone, by a Re-check or by a reopen (it only grows)."""
        if not self._fitted:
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
        bar = self.report.verticalScrollBar().sizeHint().width()
        self.report.setMinimumWidth(self.grid_host.minimumSizeHint().width() + frame + bar)
        width = max(self.width(), self.minimumWidth(), self.report.minimumWidth() + m.left() + m.right())
        inner = width - m.left() - m.right() - frame
        want = self._grid_height(inner) + frame
        # everything else at this width, with the report at zero
        self.report.want = 0
        self.report.setMinimumHeight(0)
        self.report.updateGeometry()
        lay.invalidate()
        rest = lay.heightForWidth(width) if lay.hasHeightForWidth() else lay.sizeHint().height()
        room = self._room_height()
        land = None                                    # where the report scrolls to (None: it does not scroll)
        if want <= room - rest:
            shown = want
        else:
            # A report that does not fit has no padding to spare under its last row: without this a report
            # 3px over its room (the grid's own bottom margin) showed a scroll bar with nothing behind it.
            g = self._grid.layout()
            g.setContentsMargins(0, g.contentsMargins().top(), 0, 0)
            self._grid.updateGeometry()
            want = self._grid_height(inner) + frame
            if want <= room - rest:
                shown = want
            else:                                      # it scrolls (the bar takes width from the rows)
                least = math.ceil(QFontMetricsF(self.font()).lineSpacing() * REPORT_MIN_LINES) + frame
                view, land = self._window(inner - bar, room - rest - frame)
                shown = max(min(want, least), view + frame)
        self.report.want = want
        self.report.setMinimumHeight(shown)
        self.report.updateGeometry()
        lay.invalidate()
        # The room the report leaves goes to the console (its stretch), up to its room lines -- but not when the
        # report scrolls: the report is then below its size hint, so a layout hands any extra height to IT, not
        # to the console, and the extra is a row cut at the viewport's edge again.
        spare = math.ceil(fm.lineSpacing() * (CONSOLE_ROOM_LINES - CONSOLE_LINES))
        height = rest + shown + (0 if land is not None else max(0, min(spare, room - rest - shown)))
        if self._fitted and self.size() != self._sized:
            width, height = max(width, self.width()), max(height, self.height())   # the user's own size
        self.resize(width, height)
        self._fitted, self._sized = True, QSize(width, height)
        self.report.land(land)

    def _window(self, width, budget):
        """``(height, scroll)`` of the report's viewport when it cannot hold every row (``budget`` px at most):
        WHOLE ROWS only, and the first row of the report's WORST level among them (the intro says to fix the
        red rows first) -- from the top when that row fits there, else scrolled down just far enough. The rows
        are measured at ``width``, the width they will have beside the scroll bar."""
        g = self._grid.layout()
        h = self._grid_height(width)
        g.setGeometry(QRect(0, 0, width, h))           # lays the rows out at that width, so cellRect can answer
        n = g.rowCount()
        ends = [g.cellRect(r, 2).bottom() + 1 for r in range(n)]

        def span(a, b):                                # the viewport showing rows a..b whole: (top, height)
            top = 0 if a == 0 else ends[a - 1]
            return top, (h if b == n - 1 else ends[b]) - top

        worst = self._worst if self._worst != "ok" else None
        target = next((i for i, lv in enumerate(self._levels) if lv == worst), None) if n else None
        a = 0
        if target is not None and target < n:
            while a < target and span(a, target)[1] > budget:
                a += 1
        b = a
        while b + 1 < n and span(a, b + 1)[1] <= budget:
            b += 1
        top, height = span(a, b) if n else (0, budget)
        return (height if height <= budget else max(budget, 0)), top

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
        says why it waits, and the dialog stays open until the step ends by itself. The guarded run is the
        engine step and little else: ``on_engine`` passes ``--no-extract``, so a first run's 1-2 minute
        template extraction (safe to stop) is never held behind this refusal."""
        if self._busy():
            if self._step == _ENGINE_FLAG:
                self._tell("Engine install still running",
                           "The engine install is still running. It copies the patched Memoria DLLs into "
                           "your game one after another, and stopping it partway could leave a mix of old "
                           "and new DLLs that the game might not start with.\n\n"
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
                "The live DLLs are backed up first (dwix-engine-backups/<timestamp>/), so it can be undone. "
                "Needed for forks of real fields and for co-op; new fields run on stock Memoria.",
        ) != QMessageBox.StandardButton.Yes:
            return
        # --no-extract: this button installs the engine and nothing else. Without it a first run extracted the
        # templates first (1-2 minutes), all of it behind closeEvent's no-stop guard. (Run setup extracts them.)
        self._run([sys.executable, "-m", "ff9mapkit", "setup", "--no-extract", "--install-engine", f],
                  "Engine install")

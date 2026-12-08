"""Output console fences, batch 8 (GUI audit, lane "console"): the trace ink, the two index spaces, and the find
bar under a running build.

* O1 -- the traceback ink was decided per pipe READ, so every ordinary line read in the same chunk as
  ``Traceback (most recent call last):`` was painted as trace (the lines before it, the next step's output after
  it). It is decided per LINE now (``logfind.trace_registers``): the anchor, the indented frames, and the
  exception line that closes it; an open traceback is carried from one read to the next (an unbuffered child
  writes a frame per read) and closed when the job ends.
* O2 -- Copy and the Jobs jump mixed QTextDocument positions (UTF-16 code units) with Python ``str`` indices, so
  after any character beyond the BMP (an emoji in a log) a selection copied one character late and a Jobs jump
  selected one character early. The find bar had the same crossing three times (the highlights, the reveal and
  "find from where I am"). One helper converts (``logfind.PositionMap``) and every crossing spends it;
  ``_copy_job`` never crossed (it slices the snapshot its span indexes) and is pinned so it stays that way.
* O3 -- with the find bar open, every coalesced refresh scrolled back to the current match while each logged line
  scrolled to the tail, so a running build made the view bounce. The timer's refresh no longer reveals. And the
  current match was an INDEX, so when the 5000-block cap trimmed matches off the front it jumped forward by the
  number trimmed; it is held by document position now, slid on the document's own ``contentsChange``.

Colour here is read from the char FORMAT Qt paints each line with (font-independent, so offscreen holds); no
width or height is claimed. Nothing reads the developer's machine: every install lookup lands on an empty tmp
game folder with the fall-through closed, the prefs store is a tmp file, no process is started (the pipe is a
stub), and every widget is drained deterministically (THE GC-CHILD LAW).
"""
from __future__ import annotations

import codecs
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtGui import QTextCursor                                   # noqa: E402
from PySide6.QtTest import QTest                                         # noqa: E402
from PySide6.QtWidgets import QApplication                               # noqa: E402

from ff9mapkit import prefs                                              # noqa: E402
from ff9mapkit.editor.theme import derive, pick_palette                  # noqa: E402
from ff9mapkit.workspace import anim, logfind, shell                     # noqa: E402

EMOJI = "\U0001F600"          # beyond the BMP: one str index, two document positions
PARTY = "\U0001F389"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path_factory, monkeypatch):
    """NEVER THE REAL INSTALL: a Workspace looks for the game while it builds. Every lookup lands on an EMPTY tmp
    game folder (made first: find_game_path trusts a path only when it exists), the fall-through (user config,
    registry, Steam, the default path) is closed, the mod-folder probe answers "no game", the deploy-target
    probe answers the stock folder, and the revert cache the Build tab scans while it builds is a tmp folder --
    not the MAIN repo's tools/scroll_out (the shape of test_workspace_dialogs_b7's pin)."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game = tmp_path_factory.mktemp("game")
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    monkeypatch.setattr(jobs, "detect_game_mod", lambda repo_root=None: None)
    monkeypatch.setattr(jobs, "detect_deploy_target", lambda repo_root=None: ("FF9CustomMap", None))
    scroll = tmp_path_factory.mktemp("scroll_out")
    monkeypatch.setattr(jobs, "scroll_out_dir", lambda repo_root: scroll)
    return game, scroll


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die HERE, not in a forced GC pass (THE GC-CHILD LAW's teardown half): batch 7 measured a dialog freed
    by a cyclic GC pass inside the next test's construction, and the process died (0xc0000374)."""
    yield
    qt_drain()


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    anim.set_enabled(False)
    shell._apply_app_theme(app, pick_palette("dark"))
    w = shell.Workspace(pick_palette("dark"))
    w.show()
    app.processEvents()
    w.output.clear()
    w._job_index = []
    yield w
    w.hide()


def test_no_test_here_finds_the_real_install(app, _no_real_install, tmp_path, monkeypatch):
    """The pin above, proven on the lookups a Workspace spends -- the revert-cache scan included, read at the call
    site that spends it (the Build tab's ledger, run while the window builds), not only at the accessor."""
    from ff9mapkit import config
    from ff9mapkit.editor import jobs
    game, scroll = _no_real_install
    assert config.find_game_path(None) == game.resolve()
    assert jobs.scroll_out_dir(None) == scroll
    seen, real = [], jobs.scan_deployed_reverts

    def spy(dict_patch, scroll_dir, **kw):
        seen.append(scroll_dir)
        return real(dict_patch, scroll_dir, **kw)

    monkeypatch.setattr(jobs, "scan_deployed_reverts", spy)
    monkeypatch.setattr(prefs, "_path", lambda: tmp_path / "prefs.json")
    w = shell.Workspace(pick_palette("dark"))
    try:
        assert seen, "the premise: building a Workspace scans the revert cache"
        assert all(s in (scroll, None) for s in seen), f"a scan read outside the pinned cache: {seen}"
    finally:
        w.hide()


def _pump(n=4):
    for _ in range(n):
        QApplication.processEvents()


def _inks(win):
    """``[(line, "trace" | "body")]`` for every non-empty line of the console, from the char format Qt paints it
    with -- the register is a colour, so the colour is what is read."""
    err = derive(dict(win.pal))["error_text"]
    out, blk = [], win.output.document().begin()
    while blk.isValid():
        it = blk.begin()
        if not it.atEnd():
            ink = it.fragment().charFormat().foreground().color().name()
            out.append((blk.text(), "trace" if ink == err else "body"))
        blk = blk.next()
    return out


class _Pipe:
    """The job's QProcess, as far as ``_drain_proc`` reads it: one canned read per call. No process starts."""

    def __init__(self, chunks):
        self.chunks = [c.encode("utf-8") for c in chunks]

    def readAllStandardOutput(self):                    # noqa: N802 (Qt name)
        return self.chunks.pop(0) if self.chunks else b""

    def bytesAvailable(self):                           # noqa: N802 (Qt name)
        return 0


def _drain(win, reads):
    """Feed ``reads`` through the job loop's real reader (``_drain_proc``), one pipe read each."""
    win._job_dec = codecs.getincrementaldecoder("utf-8")("replace")
    win._job_out, win._job_tail = [], ""
    real = getattr(win, "proc", None)
    win.proc = _Pipe(reads)
    try:
        for _ in reads:
            win._drain_proc()
    finally:
        win.proc = real


# ============================================================================ O1: the trace ink, per line
def test_the_ground_can_tell_the_two_registers_apart(win):
    """The premise every O1 fence reads through: on this palette the trace ink and the body ink differ."""
    assert derive(dict(win.pal))["error_text"] != win.pal["log_fg"]


def test_a_read_holding_a_traceback_paints_only_the_traceback(win):
    """ONE read carrying ordinary lines, a whole traceback, and the next step's output: only the traceback (its
    anchor, its frames, its exception line) is trace. Per chunk, all seven lines were."""
    win._log_job_text("wrote scene.bgx\nwrote field.eb\n"
                      "Traceback (most recent call last):\n"
                      "  File \"ff9mapkit/import.py\", line 88, in scan\n"
                      "    walk = data['walkmesh']\n"
                      "KeyError: 'walkmesh'\n"
                      "retrying with --verbatim")
    assert _inks(win) == [
        ("wrote scene.bgx", "body"),
        ("wrote field.eb", "body"),
        ("Traceback (most recent call last):", "trace"),
        ("  File \"ff9mapkit/import.py\", line 88, in scan", "trace"),
        ("    walk = data['walkmesh']", "trace"),
        ("KeyError: 'walkmesh'", "trace"),
        ("retrying with --verbatim", "body"),
    ]


def test_a_traceback_written_one_frame_per_read_keeps_its_ink(win):
    """An UNBUFFERED child (run_job sets PYTHONUNBUFFERED) writes a traceback a line or two per read. The open
    traceback is carried from read to read: its frames, arriving in reads with no anchor, are still trace, and the
    line read beside the anchor is not."""
    _drain(win, ["wrote scene.bgx\nTraceback (most recent call last):\n",
                 "  File \"x.py\", line 3, in f\n",
                 "    boom()\n",
                 "ValueError: bad camera\nnext step ok\n"])
    assert _inks(win) == [
        ("wrote scene.bgx", "body"),
        ("Traceback (most recent call last):", "trace"),
        ("  File \"x.py\", line 3, in f", "trace"),
        ("    boom()", "trace"),
        ("ValueError: bad camera", "trace"),
        ("next step ok", "body"),
    ]


def test_crlf_output_gains_no_blank_line_at_a_register_edge(win):
    """A Python child on Windows writes CRLF. Cut into runs at each register change, a run ending in a lone CR is
    a paragraph break to Qt, so every edge of a traceback grew a blank line -- a defect only the per-line writer
    could have (one insert per read kept each CR beside its LF). Every block is read, the empty ones included."""
    _drain(win, ["wrote a\r\nTraceback (most recent call last):\r\n  File \"x.py\", line 3, in f\r\n"
                 "ValueError: v\r\nafter\r\n"])
    doc, blocks = win.output.document(), []
    blk = doc.begin()
    while blk.isValid():
        blocks.append(blk.text())
        blk = blk.next()
    assert blocks == ["wrote a", "Traceback (most recent call last):", "  File \"x.py\", line 3, in f",
                      "ValueError: v", "after"]
    assert [ink for _t, ink in _inks(win)] == ["body", "trace", "trace", "trace", "body"]


def test_a_job_that_ends_inside_a_traceback_does_not_hand_it_to_the_next(win):
    """A child killed mid-traceback leaves it open -- here with its last frame still newline-less in the tail, so
    the job's end logs it as trace. The job's end then closes it, so the next job's first line is body, not
    painted as the old traceback's exception line."""
    _drain(win, ["Traceback (most recent call last):\n  File \"x.py\", line 3, in f"])
    win._flush_job_output()
    assert _inks(win) == [("Traceback (most recent call last):", "trace"),
                          ("  File \"x.py\", line 3, in f", "trace")]
    _drain(win, ["wrote scene.bgx\n"])
    assert _inks(win)[-1] == ("wrote scene.bgx", "body")


def test_a_read_that_holds_only_part_of_a_line_keeps_the_traceback_open(win):
    """A read that ends mid-line logs nothing (its text waits in the tail for the newline), so it must not reach the
    line rule at all. It did, as an empty string -- which the rule read as a BLANK line, the one thing that closes
    a traceback with no ink -- so every frame and the exception line after such a read lost the error ink. Python
    3.11/3.12 write a traceback in pieces (the indent, the source, the newline apart), so the read is real."""
    _drain(win, ["Traceback (most recent call last):\n  File \"x.py\", line 3, in f\n", "    ", "boom()\n",
                 "ValueError: bad\n", "after\n"])
    assert _inks(win) == [
        ("Traceback (most recent call last):", "trace"),
        ("  File \"x.py\", line 3, in f", "trace"),
        ("    boom()", "trace"),
        ("ValueError: bad", "trace"),
        ("after", "body"),
    ]


def test_a_line_split_across_reads_keeps_its_ink(win):
    """The same hole from the other side: a frame line and the exception line each cut in two by the pipe."""
    _drain(win, ["Traceback (most recent call last):\n", "  File \"x.py\", line 3, in f", "\n    boom()\n",
                 "ValueError", ": v\n", "after\n"])
    assert _inks(win) == [
        ("Traceback (most recent call last):", "trace"),
        ("  File \"x.py\", line 3, in f", "trace"),
        ("    boom()", "trace"),
        ("ValueError: v", "trace"),
        ("after", "body"),
    ]


def test_a_line_that_only_mentions_the_anchor_is_not_a_traceback(win):
    """The interpreter writes the anchor as a line of its own. A line that merely QUOTES it opened a traceback, so the
    next unindented ordinary line was painted as its exception line."""
    win._log_job_text("lint: see 'Traceback (most recent call last):' above\nwrote field.eb\ndone")
    assert [ink for _t, ink in _inks(win)] == ["body", "body", "body"]


def _real_traceback(raiser):
    """The interpreter's OWN rendering of what ``raiser`` raises (traceback.format_exception, in-process), so the
    fences below read the text Python really writes rather than a transcription of it."""
    import traceback
    try:
        raiser()
    except BaseException as e:                          # noqa: BLE001 -- every kind is rendered, nothing is kept
        return "".join(traceback.format_exception(e)).rstrip("\n").split("\n")
    raise AssertionError("the raiser did not raise")


def _raise_group():
    errs = []
    for cls in (ValueError, TypeError):
        try:
            raise cls("bad camera")
        except Exception as e:                          # noqa: BLE001
            errs.append(e)
    raise ExceptionGroup("two failures", errs)          # noqa: F821 -- a builtin on the kit's 3.11 floor


def test_an_exception_group_closes_at_its_own_last_line(win):
    """An exception group draws its traceback inside a ``+``/``|`` frame, so EVERY line of it is indented -- the
    nested sub-tracebacks and its own exception line included. The plain rule waited for an unindented line to
    close it and so painted the first ordinary line AFTER the group as its exception line."""
    tb = _real_traceback(_raise_group)
    assert tb[0].lstrip().startswith("+ Exception Group"), "the premise: the interpreter's group rendering"
    assert any(ln.lstrip(" |").startswith("Traceback") for ln in tb[1:]), "the premise: nested sub-tracebacks"
    win._log_job_text("\n".join(["wrote a", *tb, "after", "wrote b"]))
    inks = _inks(win)
    assert inks[0] == ("wrote a", "body")
    assert [ink for _t, ink in inks[1:-2]] == ["trace"] * len(tb), "every line of the group is trace"
    assert inks[-2:] == [("after", "body"), ("wrote b", "body")]


def test_a_chained_traceback_keeps_both_tracebacks_and_not_the_prose_between(win):
    """Two tracebacks joined by the interpreter's own "During handling ..." line: both are trace, the line between
    them is body, and so is the program's next line."""
    def raiser():
        try:
            raise KeyError("walkmesh")
        except KeyError:
            raise ValueError("bad camera")             # noqa: B904 -- the implicit chain is the point
    tb = _real_traceback(raiser)
    win._log_job_text("\n".join([*tb, "after"]))
    inks = [(t, ink) for t, ink in _inks(win)]
    joint = [t for t, _ink in inks if t.startswith("During handling")]
    assert joint and dict(inks)[joint[0]] == "body"
    assert [t for t, ink in inks if ink == "trace" and t.endswith("Traceback (most recent call last):")] \
        == ["Traceback (most recent call last):"] * 2
    assert inks[-1] == ("after", "body")
    assert dict(inks)["ValueError: bad camera"] == "trace" and dict(inks)["KeyError: 'walkmesh'"] == "trace"


def test_the_line_rule():
    """The pure rule: anchor, indented frames, then the first unindented line closes it; a blank line closes it with
    no ink; the open state is returned for the next read. The anchor is the interpreter's whole line (after the
    exception-group frame), never a mention of it."""
    marks, open_ = logfind.trace_registers(["a", "Traceback (most recent call last):", "  File x", ""])
    assert marks == [False, True, True, False] and not open_
    marks, open_ = logfind.trace_registers(["Traceback (most recent call last):", "  File x"])
    assert open_
    marks, open_ = logfind.trace_registers(["    frame()", "OSError: gone", "after"], open_)
    assert marks == [True, True, False] and not open_
    marks, open_ = logfind.trace_registers(["lint: see 'Traceback (most recent call last):' above", "wrote x"])
    assert marks == [False, False] and not open_
    marks, open_ = logfind.trace_registers(["Traceback (most recent call last):\r", "  File x", "E: y"])
    assert marks == [True, True, True], "a stray CR after the anchor is still the anchor"
    marks, open_ = logfind.trace_registers(["  + Exception Group Traceback (most recent call last):",
                                            "  | ExceptionGroup: eg (1 sub-exception)"])
    assert marks == [True, True] and open_, "a group stays open until a line leaves its frame"
    marks, open_ = logfind.trace_registers(["    +------------------------------------", "after"], open_)
    assert marks == [True, False] and not open_


# ============================================================================ O2: one conversion, every crossing
def _qt_starts(doc, needle):
    """Where Qt's own find puts ``needle``: document positions, the ground truth of the document space."""
    out, cur = [], QTextCursor(doc)
    while True:
        cur = doc.find(needle, cur)
        if cur.isNull():
            return out
        out.append(cur.selectionStart())


def test_the_map_agrees_with_qt_beyond_the_bmp(win):
    """Driven against the real QTextDocument.find on text that mixes BMP non-ASCII (CJK, a check mark, an accent)
    with characters beyond it, in both directions -- the assumption the first build made, now a measured map."""
    win.output.setPlainText(f"a{EMOJI}b wrote\nJosé 日本 wrote ✓\n{PARTY}{EMOJI} wrote x"
                            f"\n\U0001D518 wrote")
    text = win.output.toPlainText()
    pm = logfind.PositionMap(text)
    qt = _qt_starts(win.output.document(), "wrote")
    py = logfind.find_all(text, "wrote")
    assert len(qt) == len(py) == 4
    assert [pm.to_doc(i) for i in py] == qt
    assert [pm.to_py(p) for p in qt] == py
    assert pm.to_doc(len(text)) == win.output.document().characterCount() - 1, "the end maps to the end"
    assert qt != py, "the premise: beyond the BMP the two spaces really do differ"


def test_copy_reads_the_selection_the_user_made_after_an_emoji(win):
    """A selection Qt made (in document positions) after an emoji: Copy sliced the str with those numbers and
    copied one character late -- 'ine b1' for 'line b1'."""
    win._log(f"build {EMOJI} done", "body")
    win._log("line b1", "body")
    win._log("line b2", "body")
    found = win.output.document().find("line b1")
    win.output.setTextCursor(found)
    win._copy_output()
    assert QApplication.clipboard().text() == "line b1"


def _seed_jobs(win):
    win._log(f"wrote {EMOJI} banner.png", "body")
    jobs = [("10:00:00", "Build field 4003", [f"wrote {PARTY} scene.bgx", "wrote field.eb"]),
            ("10:00:01", "Deploy field 4003", ["deploy ok"])]
    for stamp, subject, lines in jobs:
        head = f"[{stamp}] {subject}"
        win._job_index.append({"head": head, "time": stamp, "subject": subject, "code": 0, "stopped": False})
        win._log(head, "head")
        for ln in lines:
            win._log(ln, "body")


def test_a_jobs_jump_selects_exactly_that_job_after_an_emoji(win):
    """The selection is read back through Qt's OWN fragment text, not through the str: the str side would cancel
    the error (a shifted selection sliced with the same shift reads right), which is how this hid. Each job holds
    an emoji of its own as well, so the end of the span crosses one too."""
    _seed_jobs(win)
    win._goto_job(0)
    cur = win.output.textCursor()
    assert cur.selection().toPlainText() == f"[10:00:00] Build field 4003\nwrote {PARTY} scene.bgx\nwrote field.eb"
    win._goto_job(1)
    assert win.output.textCursor().selection().toPlainText() == "[10:00:01] Deploy field 4003\ndeploy ok"
    assert win.output.textCursor().position() < win.output.textCursor().anchor(), "still selected backward"


def test_copy_after_a_jump_and_copy_job_both_give_the_job(win):
    """The two routes to "this job's text" agree, and agree with the job. _copy_job never crossed into the
    document (its span indexes the snapshot it slices): pinned so a later edit cannot make it cross."""
    _seed_jobs(win)
    want = f"[10:00:00] Build field 4003\nwrote {PARTY} scene.bgx\nwrote field.eb"
    win._goto_job(0)
    win._copy_output()
    assert QApplication.clipboard().text() == want
    win._copy_job(0)
    assert QApplication.clipboard().text() == want


def _loud(win):
    pal = win._find_bar._pal
    hits = [s for s in win.output.extraSelections() if s.format.background().color().name() == pal["accent"]]
    assert len(hits) == 1, "exactly one current match"
    return QTextCursor(hits[0].cursor)          # a COPY: the struct's own cursor dies with the temporary list


def test_every_find_highlight_covers_its_match_after_an_emoji(win, app):
    """The highlights were painted at str offsets: after an emoji each mark sat one character early (' wrot'
    for 'wrote'). The needle may hold an emoji itself, so the END is converted too."""
    win._log(f"{EMOJI} wrote a", "body")
    win._log(f"{PARTY}{EMOJI} wrote b", "body")
    win._log(f"wrote {EMOJI} c", "body")
    win._open_find("wrote")
    _pump()
    marks = [s.cursor.selectedText() for s in win.output.extraSelections()]
    assert marks == ["wrote"] * 3
    win._find_bar.field.setText(f"{EMOJI} c")
    _pump()
    assert [s.cursor.selectedText() for s in win.output.extraSelections()] == [f"{EMOJI} c"]


DOTTED_I = "İ"           # LATIN CAPITAL I WITH DOT ABOVE: str.lower() spells it as TWO code points


def test_a_case_blind_find_is_not_moved_by_a_letter_that_lowers_longer(win, app):
    """The default (case-blind) find lowercased the whole text and returned offsets into THAT -- but lower() is not
    length-preserving: one dotted capital I becomes two code points, so every offset after it, on every later line
    too, was one place late and the highlight read 'rote '. The offsets now index the text itself."""
    assert logfind.find_all(f"{DOTTED_I} wrote", "wrote") == [2]
    assert logfind.find_all("a.b a+b A+B", "a+b") == [4, 8], "the needle is a literal, never a pattern"
    win._log(f"{DOTTED_I}stanbul wrote a", "body")
    win._log("Wrote b", "body")
    win._open_find("wrote")
    _pump()
    assert [s.cursor.selectedText() for s in win.output.extraSelections()] == ["wrote", "Wrote"]


def test_find_starts_from_where_the_cursor_is_after_an_emoji(win, app):
    """"Find from where I am" compared the cursor's DOCUMENT position with str offsets, so after an emoji a
    cursor sitting exactly on a match skipped it for the next one."""
    win._log(f"{EMOJI} wrote a", "body")
    win._log("wrote b", "body")
    win._log("wrote c", "body")
    at = win.output.document().find("wrote b").selectionStart()
    cur = win.output.textCursor()
    cur.setPosition(at)
    win.output.setTextCursor(cur)
    win._open_find("wrote")
    _pump()
    assert win._find_bar.count.text() == "2 / 3"
    assert _loud(win).block().text() == "wrote b"


# ============================================================================ O3: the find bar under a running build
def _wait_settled(bar, ms=2000):
    """Let the coalescing timer fire for real (180ms), the way a running build's output reaches it."""
    waited = 0
    while bar._restat.isActive() and waited < ms:
        QTest.qWait(20)
        waited += 20
    assert not bar._restat.isActive(), "the find bar's refresh timer never fired"
    _pump()


def test_streaming_output_does_not_drag_the_view_back_to_the_match(win, app):
    """Every logged line scrolls the console to its tail. The timer's refresh used to reveal the match again, so
    the view went tail, match, tail, match for as long as the build ran. It re-counts and re-paints now, and the
    view stays where the output put it."""
    for i in range(120):
        win._log(f"wrote file{i:03d}.bin", "body")
    win._raise_console()
    win._open_find("file003")
    _pump()
    bar, sb = win._find_bar, win.output.verticalScrollBar()
    assert sb.maximum() > 0, "the premise: the log is taller than its view"
    assert win.output.textCursor().position() == _loud(win).selectionStart(), "opening the bar reveals the match"
    at_match = sb.value()
    for i in range(30):                                  # a burst of a running build, one match among it
        win._log("file003 copied again" if i == 15 else f"step {i}", "body")
    _pump()
    end, at_tail = win.output.document().characterCount() - 1, sb.value()
    assert win.output.textCursor().position() == end and at_tail > at_match, "the premise: the log followed its tail"
    _wait_settled(bar)
    assert bar.count.text() == "1 / 2", "the refresh still ran: it counted the new match"
    assert win.output.textCursor().position() == end, "the refresh moved the cursor back to the match"
    assert sb.value() == at_tail, "the refresh scrolled the view away from the tail"


def _cursor_to_end(win):
    cur = win.output.textCursor()
    cur.movePosition(QTextCursor.MoveOperation.End)
    win.output.setTextCursor(cur)
    return cur.position()


def test_a_typed_needle_a_case_toggle_and_a_step_each_reveal(win, app):
    """The other half of the line drawn above: a person's act moves the view to a match -- each act on its own, with
    the bar ALREADY open (opening the bar reveals by itself, so a needle typed through the opener proves nothing)."""
    for i in range(120):
        win._log(f"wrote file{i:03d}.bin", "body")
    win._raise_console()
    win._open_find("zzz")
    _pump()
    bar = win._find_bar
    assert bar.count.text() == "no matches", "the premise: the bar is open on a needle that finds nothing"
    end = _cursor_to_end(win)
    bar.field.setText("file00")                          # typed, into the open bar
    _pump()
    at = win.output.textCursor().position()
    assert at != end and at == _loud(win).selectionStart(), "a typed needle did not reveal its match"
    end = _cursor_to_end(win)
    bar.btn_case.click()                                 # the case toggle
    _pump()
    at = win.output.textCursor().position()
    assert at != end and at == _loud(win).selectionStart(), "the case toggle did not reveal the match"
    bar.next_match()                                     # a step
    _pump()
    assert win.output.textCursor().position() == _loud(win).selectionStart()
    assert _loud(win).block().text() == "wrote file001.bin"


def _trim_log(win):
    """A log at its block cap (shrunk to 10 here) holding ten matches, 'hit 0'..'hit 9'."""
    win.output.setMaximumBlockCount(10)
    for i in range(10):
        win._log(f"hit {i}", "body")


def test_the_current_match_survives_a_trim(win, app):
    """The cap drops blocks off the FRONT. An index-held current match jumped forward by the number of matches
    trimmed -- 'hit 3' became 'hit 6' after three lines were trimmed. Held by position, it stays 'hit 3'."""
    _trim_log(win)
    win._open_find("hit")
    _pump()
    bar = win._find_bar
    for _ in range(3):
        bar.next_match()
    assert _loud(win).block().text() == "hit 3"
    for i in range(3):
        win._log(f"noise {i}", "body")
    assert win.output.document().begin().text() == "hit 3", "the premise: three lines were trimmed"
    _wait_settled(bar)
    assert bar.count.text() == "1 / 7"
    assert _loud(win).block().text() == "hit 3"


def test_a_trimmed_current_match_resumes_at_the_first_survivor(win, app):
    """When the trim takes the current match itself, the bar resumes at the first match that survived it -- not at
    whatever now sits at the old index."""
    _trim_log(win)
    win._open_find("hit")
    _pump()
    bar = win._find_bar
    bar.next_match()
    assert _loud(win).block().text() == "hit 1"
    for i in range(3):
        win._log(f"noise {i}", "body")
    _wait_settled(bar)
    assert bar.count.text() == "1 / 7"
    assert _loud(win).block().text() == "hit 3"


def test_a_step_before_the_refresh_steps_on_the_live_log(win, app):
    """Enter pressed inside the 180ms window after a trim stepped through positions the trim had already shifted:
    the counter read the old total and the highlight sat on the wrong text. A step re-reads first."""
    _trim_log(win)
    win._open_find("hit")
    _pump()
    bar = win._find_bar
    for _ in range(3):
        bar.next_match()
    for i in range(3):
        win._log(f"noise {i}", "body")
    assert bar._restat.isActive(), "the premise: the refresh is still pending"
    bar.next_match()
    assert bar.count.text() == "2 / 7"
    assert _loud(win).block().text() == "hit 4"
    assert _loud(win).selectedText() == "hit"


def test_a_step_right_after_the_trim_took_the_current_match_lands_on_the_first_survivor(win, app):
    """Enter inside the refresh window, after the trim took the CURRENT match itself: the re-read already resumes at
    the first survivor -- the right "next", and the user sees no current mark to step from (the trimmed one went with
    its text) -- so the step must take it, not add one more on top and skip it."""
    _trim_log(win)
    win._open_find("hit")
    _pump()
    bar = win._find_bar
    bar.next_match()
    assert _loud(win).block().text() == "hit 1"
    for i in range(3):
        win._log(f"noise {i}", "body")
    assert bar._restat.isActive(), "the premise: the refresh is still pending"
    bar.next_match()
    assert bar.count.text() == "1 / 7"
    assert _loud(win).block().text() == "hit 3"


def test_a_step_after_the_console_was_collapsed_through_a_trim(win, app):
    """A collapsed console hides the find bar, so a trim then arms no refresh: the bar kept the old spans and the old
    index, and the first step after the console came back stepped through them -- 'hit 7' at '5 / 10' where
    'hit 4' at '2 / 7' was right, the jump-forward-by-the-trim defect again. The bar now knows its spans are stale
    whatever its visibility, re-reads when it is shown again (without moving the view), and a step re-reads first."""
    _trim_log(win)
    win._open_find("hit")
    _pump()
    bar = win._find_bar
    for _ in range(3):
        bar.next_match()
    assert _loud(win).block().text() == "hit 3"
    win._toggle_console(False)
    assert not bar.isVisible(), "the premise: collapsing the console hides the bar"
    for i in range(3):
        win._log(f"noise {i}", "body")
    assert win.output.document().begin().text() == "hit 3", "the premise: three lines were trimmed"
    win._toggle_console(True)
    _pump()
    assert bar.isVisible()
    assert bar.count.text() == "1 / 7", "the counter still read the spans from before the trim"
    assert _loud(win).block().text() == "hit 3"
    bar.next_match()
    assert bar.count.text() == "2 / 7"
    assert _loud(win).block().text() == "hit 4"


def test_an_all_bmp_log_pays_nothing_for_the_conversion(win, app, monkeypatch):
    """The map costs a bisect per match end, on the GUI thread, once per burst of a running build -- 1-3.5ms of a
    full-depth refresh where it runs. A log with no character beyond the BMP (the common case) needs none: the two
    index spaces are the same there. Beyond the BMP the conversion still runs, and the marks still cover their
    matches."""
    calls = []

    class Spy(logfind.PositionMap):
        __slots__ = ()

        def to_doc(self, i):
            calls.append(i)
            return super().to_doc(i)

    monkeypatch.setattr(logfind, "PositionMap", Spy)
    for i in range(40):
        win._log(f"wrote file{i:03d}.bin", "body")
    win._open_find("wrote")
    _pump()
    assert win._find_bar.count.text() == "1 / 40"
    assert calls == [], f"an all-BMP log converted {len(calls)} offsets"
    win._log(f"wrote {EMOJI} x", "body")
    win._find_bar.refresh()
    assert calls, "beyond the BMP the conversion must still run"
    assert [s.cursor.selectedText() for s in win.output.extraSelections()] == ["wrote"] * 41


def test_the_traceback_anchor_is_one_constant(app):
    """One spelling of the interpreter's anchor, in the PySide6-free backend the failure-anchor scan lives in; the
    console's rule reads that one. The shell's alias had no reader left, so it is gone (a constant nobody reads is a
    second place to forget to change)."""
    from ff9mapkit.editor import feedback
    assert logfind.TRACE_ANCHOR is feedback.TRACEBACK_HEADER
    assert not hasattr(shell.Workspace, "_TRACE_ANCHOR")


def test_the_held_match_slides_with_an_edit(app):
    """The rule ``_doc_edit`` applies, on a bare bar: an edit before the match slides it by the net length, one
    after it moves nothing, one through it resumes at the edit point, and a same-length change moves nothing."""
    from PySide6.QtWidgets import QPlainTextEdit
    ed = QPlainTextEdit()
    bar = logfind.FindBar(ed, pick_palette("dark"))
    bar._cur_at = (20, 23)
    bar._doc_edit(0, 6, 0)
    assert bar._cur_at == (14, 17)
    bar._doc_edit(30, 0, 8)
    assert bar._cur_at == (14, 17)
    bar._doc_edit(14, 2, 2)
    assert bar._cur_at == (14, 17)
    bar._doc_edit(0, 15, 0)
    assert bar._cur_at == (0, 0)

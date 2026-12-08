"""World-tab recipe fences, batch 9 tail (``world/recipe.py``, ``workspace/worldrecipe.py``): W1, the wedged World tab.

Open... discarded the author's draft, set the bar's queue and composed the recipe row by row. When anything in a
composing callback raised -- ``recipe.dumps_one`` refusing a hand-added ``made = 2024-05-01`` (TOML has dates, a
recipe row never holds one), a TOML ``nan`` in ``center`` -- ``worldforest._run_done`` handed the error to
sys.excepthook and nothing cleared the queue or closed the step ``draft.begin_step`` had opened: Undo, Redo, Save and
Open stayed disabled, the tab could not change folder, and the bar said "Composing <name>: 0 row(s) done, N to go..."
until the Workspace restarted. A lifted step's put-back had the same shape.

* (b) ``recipe.loads`` refuses a row the writer cannot write back -- a date, a time, a date-time, a table, nan or inf,
  a key named ``table`` -- naming the table, the row and the key, and holds every row it takes to THE ROUND TRIP: the
  text the writer writes for it reads back as that row. The writer escapes what TOML refuses raw in a string (a
  newline, a control character) and quotes a key that is not bare. So Open refuses such a recipe in words BEFORE it
  asks to replace the draft, and a recipe it takes composes the rows in the file. The writer stays the recipe's own (a
  recipe value is never a date, by design). ``recipe_target`` refuses a ``target_disc`` that is not a whole number.
* (a) every done of the compose chain, of an edit's lift and put-back, and of an in-game step's revert chain is
  guarded at its start site: a failure stops that step cleanly -- an opened recipe's row taken back
  (``draft.abort_step``) with the rows before it kept, an edit cancelled on the bar's worker (``draft.cancel_edit``)
  with the draft exactly as it was, an in-game step's chain ended as a failed revert with the game put back -- the
  holds let go, and the bar says which row failed and why. The stop itself is failure-safe (its abort starts before
  the bar is read again; a stop that raises still lets go), and a stop's note is said whatever the tab's redraw does.

Hermetic: every install and draft is a tmp tree (``_no_real_install`` and ``_pin`` close the real-install
fall-through), every job is in-process or scripted, and the unhandled-error hook is swapped on the importing module's
NAME (``worldforest.sys``), never process-wide. Offscreen: behaviour and words only, no geometry claim; every widget
is parked by ``qt_drain`` (THE GC-CHILD LAW)."""
from __future__ import annotations

import inspect
import os
import re
import sys
import threading
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit.world import draft as D                                  # noqa: E402
from ff9mapkit.world import recipe as RC                                # noqa: E402

from .test_world_forestedit import _fake_mirror, _no_real_install  # noqa: E402,F401  (autouse: no real install)
from .test_worldcoast import _pin  # noqa: E402,F401  (autouse: the install guard)
from .test_worldedit import _draft as _draft3                           # noqa: E402  (blocks (0,0), (1,0), (10,5))
from .test_worldedit import _row, _step                                 # noqa: E402  (a step its verb ledgered)
from .test_worldrecipe import T00, T10, InProcess, _draft, _tree, _two_islands      # noqa: E402

FOREST = {"table": "forest", "center": [26.0, -26.0], "donor": "15,15"}
MOUNTAIN = {"table": "mountain", "center": [90.0, -26.0], "donor": "0,0"}
FAR = {"table": "mountain", "center": [1000.0, -1000.0], "donor": "0,0"}      # reads blocks far from (0, 0)
SINK = {"table": "sink", "at": [90.0, -26.0]}                                 # its window rings (1, 0): (0, 0) too
ELLIPSIS = "\u2026"


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die HERE, not in a forced GC pass (THE GC-CHILD LAW's teardown half)."""
    yield
    qt_drain()


class _Hook:
    """``worldforest.sys`` with its excepthook recorded: every unhandled error a done let out lands here. Swapped on
    the importing module's NAME, never on ``sys`` itself (process-wide)."""

    def __init__(self):
        self.seen = []

    def __getattr__(self, name):
        return getattr(sys, name)

    def excepthook(self, *a):
        self.seen.append(a)


@pytest.fixture()
def hook(monkeypatch, app):
    from ff9mapkit.workspace import worldforest as WF
    h = _Hook()
    monkeypatch.setattr(WF, "sys", h)
    return h


class _Later:
    """A runner whose done comes LATER, on the window's thread, through ``worldforest._run_done`` -- as JobRunner
    delivers it, where the bar's own guard is all that stands between a done that raises and sys.excepthook (the
    in-process runner calls its done inline, nested inside a guarded step done, so it cannot tell). ``run``: the job
    runs here first (``cli.main``, in-process); else it ends 0, having written nothing. ``kill_raises``: a kill that
    raises (the disk refusing the job's end), after it has dropped the job. Its done rides a QTimer, so every test
    that uses it requests ``seam_watchdog``: a failure path that grew a real prompt would otherwise wait on it
    forever instead of failing (tests/test_seam_watchdog_b9.py holds every timer-driven test to that)."""

    def __init__(self, run=False, kill_raises=None):
        self.argvs, self._run, self._job, self.kill_raises = [], run, None, kill_raises

    def start(self, argv, cwd, done):
        from PySide6.QtCore import QTimer

        from ff9mapkit import cli
        from ff9mapkit.workspace import worldforest as WF
        argv = [str(a) for a in argv]
        self.argvs.append(argv)
        code = cli.main(argv[3:]) if self._run else 0
        job = self._job = {"killed": False}

        def deliver():
            if job["killed"] or self._job is not job:
                return
            self._job = None
            WF._run_done(done, code, "")
        QTimer.singleShot(0, deliver)

    def kill(self):
        job, self._job = self._job, None
        if job is not None:
            job["killed"] = True
        if self.kill_raises is not None:
            raise self.kill_raises

    def busy(self):
        return self._job is not None


class _Gate:
    """A draft call held on the bar's worker until the test has read the bar: the thread it ran on, and what the bar
    said meanwhile. ``when`` picks the call to hold (every other caller passes straight through)."""

    def __init__(self, fn, when):
        self.fn, self.when, self.threads = fn, when, []
        self.entered, self.go = threading.Event(), threading.Event()

    def __call__(self, *a, **k):
        if self.when():
            self.threads.append(threading.current_thread())
            self.entered.set()
            self.go.wait(5)
        return self.fn(*a, **k)


def _bar(game, src, tmp_path, runner, **kw):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    kw.setdefault("ask", lambda *a: True)
    return RecipeBar(pick_palette("dark"), game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                     drafts_root=tmp_path / "drafts", **kw)


def _pump(app, until, secs=20):
    import time
    t = time.time()
    while not until():
        assert time.time() - t < secs, "the bar's worker never finished"
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()


def _put(d, cells, writes, row, label):
    D.begin_step(d, cells)
    for rel, data in writes.items():
        (d / rel).write_bytes(data)
    return D.commit_step(d, dict(row), label)


def _let_go(bar, holds=None):
    """The bar holds nothing and offers its history again: no queue, no edit, Open live, the folder free."""
    assert bar._queue is None and bar._edit is None and not bar.holding() and not bar._busy()
    assert not bar.open_btn.isHidden() and bar.open_btn.isEnabled()
    if holds is not None:
        assert holds and holds[-1] is False, "the tab was never told the bar let go (the folder stays locked)"


def _pending(d) -> bool:
    return (Path(d) / D.HISTORY_DIR / D._PENDING).exists()


def _flaky(bar, when, times=1, err=None):
    """``bar.refresh`` raising ``times`` times while ``when()`` (a reader holding the history a moment). On the
    instance: the method is the bar's own, never a Qt virtual."""
    real, left = bar.refresh, [times]

    def refresh():
        if left[0] and when():
            left[0] -= 1
            raise err or PermissionError(13, "a reader holds it")
        return real()
    bar.refresh = refresh
    return left


# ---------------------------------------------------------------- (b) the library refuses what its writer cannot write
@pytest.mark.parametrize("value, words", [
    ("2024-05-01", "a date (2024-05-01)"),
    ("2024-05-01T10:30:00", "a date and time (2024-05-01T10:30:00)"),
    ("10:30:00", "a time of day (10:30:00)"),
    ("{ a = 1 }", "a table"),
    ("[nan, -26.0]", "nan (not a finite number)"),
    ("inf", "inf (not a finite number)"),
    ("[[1.0, 2.0], [3.0, { b = 2 }]]", "a table"),
])
def test_loads_refuses_a_row_value_the_writer_cannot_write_naming_its_row_and_key(value, words):
    """A recipe row the recipe's own writer cannot write back is refused by loads, in words: the table, its row (and
    step) and the key, and what the value is. Before the fix loads took it, and dumps_one raised mid-compose."""
    text = RC.dumps([FOREST, MOUNTAIN]) + f"made = {value}\n"           # (the last table's key: the mountain's)
    with pytest.raises(ValueError) as caught:
        RC.loads(text)
    said = str(caught.value)
    assert said.startswith("[[mountain]] row 1 (step 2), key made: a recipe value cannot be "), said
    assert words in said and "A recipe row holds numbers, text, true or false, and lists of them" in said, said
    with pytest.raises(ValueError, match=re.escape(words)):              # the writer says the same, at its one rule
        RC.dumps_one({**MOUNTAIN, "made": tomllib.loads(f"v = {value}")["v"]})


def test_loads_still_reads_every_row_the_writer_writes_and_refuses_a_table_that_is_not_rows():
    rows = [FOREST, {"table": "island", "center": [500.0, -500.0], "seed": 3.0, "coast_edits": [["cliff", 1.5, 2]]},
            {"table": "building2", "cell": [3, 4], "building": "keep", "when": "scenario >= 100", "at": [1.0, 2.0]},
            {"table": "sink", "at": [90.0, -26.0], "cluster": True}]
    assert RC.loads(RC.dumps(rows)) == [rows[1], rows[3], rows[0], rows[2]]    # (the compose tiers' order)
    for text in ("forest = 5\n", 'forest = ["a"]\n'):
        with pytest.raises(ValueError, match=re.escape("forest is not a list of [[forest]] rows")):
            RC.loads(text)                                               # (a TypeError out of Open's slot before)


BASE = '[[forest]]\nstep = 1\ncenter = [26.0, -26.0]\ndonor = "15,15"\n'


@pytest.mark.parametrize("extra", [
    'note = "line one\\nline two"',                  # a newline: written raw, the row file did not parse
    'note = """\nscenario >= 100\n"""',               # a multi-line string (a hand-written when)
    'note = "a\\tb\\u0001c\\u007fd\\r\\f\\b"',         # a tab, a control character, DEL
    "note = 'C:\\path\\to \"it\"'",                     # a literal string: backslashes and quotes
    '"made by" = "me"',                               # a key that needs quotes: written bare, it did not parse
    '"a.b" = 1',                                      # a dotted key: written bare, it read back as a table a.b
    '"" = 1',                                         # the empty key
    '"caf\u00e9" = "\u00e9t\u00e9"',                  # a key and text past ASCII
])
def test_the_writer_writes_back_every_row_loads_takes(extra):
    """THE ROUND TRIP (review of W1): every row loads takes, written by the writer each compose uses, reads back as
    the row in the file. Raw, a newline or a control character in a string, and a key that is not bare, were written
    as TOML that did not parse (or parsed as another row), after Open had deleted the author's draft."""
    row = RC.loads(BASE + extra + "\n")[0]
    back = tomllib.loads(RC.dumps_one(row))["forest"][0]
    assert back.pop("step") == 1 and back == {k: v for k, v in row.items() if k != "table"}


def test_the_round_trip_refuses_any_row_the_writer_would_write_back_otherwise(monkeypatch):
    """THE ROUND TRIP is a law at loads, not a hope in the writer: with the old writer put back (strings unescaped,
    keys bare), loads refuses the rows it would break, in words, naming the row and the key."""
    monkeypatch.setattr(RC, "_string", lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"')
    with pytest.raises(ValueError, match=re.escape("[[forest]] row 1 (step 1): the recipe writer cannot write it as "
                                                   "TOML that reads back (")):
        RC.loads(BASE + 'note = "line one\\nline two"\n')
    monkeypatch.setattr(RC, "_key", str)
    with pytest.raises(ValueError, match=re.escape("[[forest]] row 1 (step 1), key a.b: the recipe writer would "
                                                   "write it back as another value or key")):
        RC.loads(BASE + '"a.b" = 1\n')


def test_loads_refuses_a_row_key_named_table():
    """A row's own ``table`` key re-routed it: loads built ``{"table": t, **row}``, so a ``[[forest]]`` row holding
    ``table = "sink"`` was composed as a sink."""
    with pytest.raises(ValueError, match=re.escape("[[forest]] row 1 (step 1), key table: a row's table is its "
                                                   "[[forest]] heading, never a key of its own")):
        RC.loads(BASE + 'table = "sink"\n')


@pytest.mark.parametrize("value, words", [
    ("2024-05-01", "a date (2024-05-01)"), ("inf", "inf (not a finite number)"), ("[9]", "a list"),
    ("true", "true"), ("9.5", "9.5 (not a whole number)"), ('"9"', 'text ("9")'),
])
def test_recipe_target_refuses_a_target_disc_that_is_not_a_whole_number(value, words):
    """int() raised a TypeError on a date or a list and an OverflowError on inf, out of Open's slot unsaid."""
    with pytest.raises(ValueError, match=re.escape(f"its target_disc is {words}: a recipe's target_disc is a whole "
                                                   "number")):
        RC.recipe_target(f"target_disc = {value}\n" + BASE)
    assert RC.recipe_target("target_disc = 9\n" + BASE) == 9 and RC.recipe_target("target_disc = 9.0\n") == 9
    assert RC.recipe_target(BASE) is None


def test_a_saved_recipe_s_folder_comment_cannot_break_it():
    """The writer's own comment: a folder name with a control character in it (a newline is a legal folder name
    off Windows) ended the comment, and the saved recipe did not parse."""
    text = RC.dumps([FOREST], base="Src\nmade = 1\x7f")
    assert RC.loads(text) == [FOREST] and "made" not in tomllib.loads(text)


# ---------------------------------------------------------------- (b) through the bar: refused before the draft goes
def test_open_refuses_an_unwritable_recipe_before_the_draft_is_asked_for_or_touched(app, hook, tmp_path):
    """THE ROW'S (b): Open... refuses the recipe in words before its "Replace the draft?" -- the author's draft is
    never deleted for a recipe that cannot compose -- and the bar stays usable. Nothing moved, so the tab is not told
    the draft did (its redraw ran for a click that changed nothing)."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"the author's forest"}, FOREST, "forest one")
    before, h0 = _tree(d), D.history(d)
    dated = tmp_path / "dated.toml"
    dated.write_text(RC.dumps([FOREST]) + "made = 2024-05-01\n", encoding="utf-8")
    asked, holds, run, redrawn = [], [], InProcess(), []
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(dated), on_hold=holds.append,
               ask=lambda title, text: asked.append(title) or True, on_changed=redrawn.append, sync=True)
    bar.open_btn.click()
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text.startswith("Not opened: [[forest]] row 1 (step 1), key made: a recipe value cannot be a date "
                           "(2024-05-01).") and text.endswith("The draft is as it was."), text
    assert asked == [] and run.argvs == [], "the draft's replacement was asked for (or a row composed) first"
    assert redrawn == [], "a refusal told the tab the draft moved"
    assert _tree(d) == before and D.history(d)["steps"] == h0["steps"] and D.history(d)["cursor"] == 1
    _let_go(bar, holds)
    assert bar.undo_btn.isEnabled() and bar.save_btn.isEnabled() and hook.seen == []


@pytest.mark.parametrize("value, words", [("2024-05-01", "a date (2024-05-01)"), ("inf", "inf (not a finite "
                                                                                      "number)"), ("[9]", "a list")])
def test_open_refuses_a_target_disc_that_is_not_a_whole_number_in_words(app, hook, tmp_path, value, words):
    game, src, d = _draft(tmp_path)
    before = _tree(d)
    bad = tmp_path / "td.toml"
    bad.write_text(f"target_disc = {value}\n" + RC.dumps([FOREST]), encoding="utf-8")
    holds = []
    bar = _bar(game, src, tmp_path, InProcess(), open_path_fn=lambda: str(bad), on_hold=holds.append, sync=True)
    bar.open_recipe()                                                    # (called, not clicked: a raise fails here)
    assert bar.status_lbl.text() == (f"Not opened: its target_disc is {words}: a recipe's target_disc is a whole "
                                     "number, the disc of the blank world it composes into (9). The draft is as it "
                                     "was.")
    assert _tree(d) == before and hook.seen == []
    _let_go(bar, holds)


class _ParseRunner:
    """world-fuse's first act, here: parse the row file it is handed (code 2 on a parse error, as the CLI says it),
    and keep the row it read. Nothing is written."""

    def __init__(self):
        self.argvs, self.rows = [], []

    def start(self, argv, cwd, done):
        self.argvs.append([str(a) for a in argv])
        recipe = Path(argv[argv.index("world-fuse") + 1])
        try:
            doc = tomllib.loads(recipe.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as e:
            done(2, f"cannot read {recipe.name}: {e}")
            return
        self.rows.append(doc)
        done(0, "")

    def kill(self):
        pass

    def busy(self):
        return False


def test_an_opened_recipe_composes_the_rows_in_the_file(app, hook, tmp_path):
    """The reviewer's end-to-end: a row holding a newline and a key that needs quotes passed loads, Open deleted the
    author's draft, and world-fuse refused the row file the writer wrote ("Illegal character"). Now the row world-fuse
    reads is the row in the file."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"the author's forest"}, FOREST, "forest one")
    nl = tmp_path / "nl.toml"
    nl.write_text(BASE + 'note = "line one\\nline two"\n"made by" = "me"\n', encoding="utf-8")
    want = {k: v for k, v in RC.loads(nl.read_text(encoding="utf-8"))[0].items() if k != "table"}
    asked, run = [], _ParseRunner()
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(nl),
               ask=lambda title, text: asked.append(title) or True, sync=True)
    bar.open_btn.click()
    assert asked == ["Replace the draft?"]
    assert bar.status_lbl.text() == "Composed nl.toml: 1 row into the draft.", bar.status_lbl.text()
    got = run.rows[0]["forest"][0]
    assert got.pop("step") == 1 and got == want and hook.seen == []


# ---------------------------------------------------------------- (a) a composing callback that raises stops cleanly
def test_a_row_that_raises_while_composing_stops_the_open_and_lets_the_bar_go(app, hook, monkeypatch, tmp_path):
    """THE AUDIT'S REPRO with the library's refusal bypassed (anything else in the callback raising is the same
    path): the date row reaches dumps_one, after its begin_step. The open stops there, the step's snapshot taken
    back ON THE WORKER (the bar saying "Stopping..." meanwhile), the row before it kept as its own step, the queue
    cleared, every hold let go, and the bar says which row failed and why. Undo, Save and Open work at once."""
    game = _two_islands(monkeypatch, tmp_path)
    src = game / "FF9CustomMap-world"
    monkeypatch.setattr(RC, "_check_rows", lambda doc: None)            # (b) off: the date reaches the compose
    dated, good, saved = tmp_path / "dated.toml", tmp_path / "good.toml", tmp_path / "saved.toml"
    dated.write_text(RC.dumps([FOREST, MOUNTAIN]) + "made = 2024-05-01\n", encoding="utf-8")
    good.write_text(RC.dumps([FOREST]), encoding="utf-8")
    holds, run, path = [], InProcess(), [dated]
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(path[0]), save_path_fn=lambda default: str(saved),
               on_hold=holds.append, sync=False)
    gate = _Gate(D.abort_step, lambda: bar._queue is not None and bool(bar._queue.get("failed")))
    monkeypatch.setattr(D, "abort_step", gate)
    bar.open_btn.click()
    assert bar.holding()
    _pump(app, gate.entered.is_set)
    stopping, held = bar.status_lbl.text(), bar.holding()
    gate.go.set()
    _pump(app, lambda: not bar.holding())
    assert stopping == f"Stopping dated.toml: taking back the writes of the row that failed{ELLIPSIS}" and held
    assert gate.threads and gate.threads[0] is not threading.main_thread(), "the stop's abort ran on the window"
    draft = tmp_path / "drafts" / "FF9CustomMap-world.draft"
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text.startswith(f"Stopped at row 2 of dated.toml, {RC.label(MOUNTAIN)}: it could not be composed (a "
                           "recipe value cannot be a date (2024-05-01)).") and "1 row before it" in text, text
    assert hook.seen == [], f"a done raised out to the excepthook: {hook.seen}"
    assert not _pending(draft), "the row's begin_step was left pending in the draft"
    h = D.history(draft)
    assert h["cursor"] == 1 and h["steps"][0]["row"] == FOREST and len(run.argvs) == 1
    _let_go(bar, holds)
    bar.save_btn.click()                                                 # Save works
    assert RC.loads(saved.read_text(encoding="utf-8")) == [FOREST]
    bar.undo_btn.click()                                                 # Undo works
    assert D.history(draft)["cursor"] == 0 and "Undone: " in bar.status_lbl.text()
    path[0] = good
    bar.open_btn.click()                                                 # Open works
    _pump(app, lambda: not bar.holding())
    assert "Composed good.toml: 1 row" in bar.status_lbl.text() and D.history(draft)["cursor"] == 1
    assert hook.seen == []


def test_a_row_the_bar_cannot_place_stops_the_open_cleanly(app, hook, monkeypatch, tmp_path):
    """No fault injected: a row whose value the writer CAN write but the bar cannot read (``center = "ab"``) raised
    in the row's own placing (``recipe.row_cells``) inside the fresh draft's done -- the same wedge, before any
    begin_step. It stops there, said, the row named by its table (its label cannot read it either)."""
    game = _two_islands(monkeypatch, tmp_path)
    src = game / "FF9CustomMap-world"
    shape = tmp_path / "shape.toml"
    shape.write_text('[[forest]]\nstep = 1\ncenter = "ab"\ndonor = "15,15"\n', encoding="utf-8")
    holds, run = [], InProcess()
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(shape), on_hold=holds.append, sync=True)
    bar.open_btn.click()
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text.startswith("Stopped at row 1 of shape.toml, a [[forest]] row: it could not be composed (") \
        and "none of the recipe's rows" in text, text
    assert hook.seen == [] and run.argvs == []
    _let_go(bar, holds)


def test_a_runner_done_that_raises_later_stops_the_open(app, seam_watchdog, hook, tmp_path):
    """The world-fuse job's done, delivered LATER through worldforest._run_done as JobRunner delivers it -- the guard
    at the runner's start is all that stands between it and the excepthook (the in-process runner's done ran nested
    in a guarded step done, so no fence could tell)."""
    game, src, d = _draft(tmp_path)
    one = tmp_path / "one.toml"
    one.write_text(RC.dumps([FOREST]), encoding="utf-8")
    holds, run = [], _Later()
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(one), on_hold=holds.append, sync=False)
    bar._row_done = lambda *a: (_ for _ in ()).throw(RuntimeError("the job's words could not be read"))
    bar.open_recipe()
    _pump(app, lambda: not bar.holding())
    assert bar.status_lbl.text() == (f"Stopped at row 1 of one.toml, {RC.label(FOREST)}: it could not be composed "
                                     "(RuntimeError: the job's words could not be read). The draft holds none of the "
                                     "recipe's rows; nothing of this row stays in it.")
    assert hook.seen == [] and len(run.argvs) == 1 and not _pending(d) and D.history(d)["cursor"] == 0
    _let_go(bar, holds)


@pytest.mark.parametrize("raises", ["once", "always"])
def test_a_tab_whose_redraw_raises_after_a_row_stops_the_open_and_says_so(app, seam_watchdog, hook, tmp_path, raises):
    """The tab's redraw (``on_changed``) raising after row 1 was recorded stops the open BETWEEN rows, said as such
    (the row named is none: row 1 is in, row 2 never began). One that keeps raising raised again inside the stop's
    own say: the bar let go behind a neutral line, the stop unsaid (review of W1). Now the note lands whatever the
    redraw does, and says the redraw failed too."""
    game, src, d = _draft(tmp_path)
    two = tmp_path / "two.toml"
    two.write_text(RC.dumps([FOREST, MOUNTAIN]), encoding="utf-8")
    calls = []

    def on_changed(draft):
        calls.append(draft)
        if raises == "always" or len(calls) == 1:
            raise RuntimeError("the view could not be read")
    holds = []
    bar = _bar(game, src, tmp_path, _Later(), open_path_fn=lambda: str(two), on_hold=holds.append,
               on_changed=on_changed, sync=False)
    bar.open_recipe()
    _pump(app, lambda: not bar.holding())
    draft = tmp_path / "drafts" / f"{src.name}.draft"
    note = ("Stopped two.toml after 1 row (RuntimeError: the view could not be read): the draft holds that one, 1 not "
            "composed.")
    if raises == "always":
        note += " The World tab could not be redrawn (RuntimeError: the view could not be read)."
    assert bar.status_lbl.text() == note and bar.status_lbl.property("state") == "error"
    assert hook.seen == [] and not _pending(draft) and D.history(draft)["cursor"] == 1
    _let_go(bar, holds)


def test_a_stop_whose_refresh_raises_still_takes_the_row_back_and_lets_go(app, seam_watchdog, hook, tmp_path):
    """The stop is failure-safe (review of W1): a refresh that raises in a row's done AND again in the stop, before
    its abort began, left the queue failed and set -- every later done a no-op, the bar wedged as before. The abort
    starts before the bar is read again, so it runs; its done lets go and says the stop. Open works again at once."""
    game, src, d = _draft(tmp_path)
    one = tmp_path / "one.toml"
    one.write_text(RC.dumps([FOREST]), encoding="utf-8")
    holds = []
    bar = _bar(game, src, tmp_path, _Later(), open_path_fn=lambda: str(one), on_hold=holds.append, sync=False)
    left = _flaky(bar, lambda: bar._queue is not None and bar._queue.get("draft") is not None, times=2)
    bar.open_recipe()
    _pump(app, lambda: not bar.holding())
    assert left == [0], "the refresh was not hit twice"
    assert bar.status_lbl.text() == (f"Stopped at row 1 of one.toml, {RC.label(FOREST)}: it could not be composed "
                                     "(a reader holds it). The draft holds none of the recipe's rows; nothing of this "
                                     "row stays in it.")
    assert hook.seen == [] and not _pending(d), "the stop's abort never ran"
    _let_go(bar, holds)
    bar.open_recipe()                                                    # Open works
    _pump(app, lambda: not bar.holding())
    assert bar.status_lbl.text() == "Composed one.toml: 1 row into the draft." and D.history(d)["cursor"] == 1


def test_a_stop_that_raises_itself_still_lets_the_bar_go(app, seam_watchdog, hook, tmp_path):
    """The stop's own last resort: one that raises before its abort began (a kill the disk refused) lets the bar go
    all the same, and says the abort is owed -- the next step, Undo or Redo finishes it (each aborts a pending step
    first). Open works again at once (its fresh draft replaces this one)."""
    game, src, d = _draft(tmp_path)
    one = tmp_path / "one.toml"
    one.write_text(RC.dumps([FOREST]), encoding="utf-8")
    holds, run = [], _Later(kill_raises=PermissionError(13, "the job's end was refused"))
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(one), on_hold=holds.append, sync=False)
    bar._row_done = lambda *a: (_ for _ in ()).throw(RuntimeError("the job's words could not be read"))
    bar.open_recipe()
    _pump(app, lambda: not bar.holding())
    assert bar.status_lbl.text() == ("Stopped one.toml after 0 rows (RuntimeError: the job's words could not be read), "
                                     "but the stop could not take the failed row's writes back (the job's end was "
                                     "refused): the draft may hold an unrecorded change, taken back when the next "
                                     "step, Undo or Redo begins.")
    assert hook.seen == [] and _pending(d)                               # (owed: the abort never began)
    _let_go(bar, holds)
    run.kill_raises = None
    del bar._row_done
    bar.open_recipe()                                                    # Open works, and finishes the abort first
    _pump(app, lambda: not bar.holding())
    assert bar.status_lbl.text() == "Composed one.toml: 1 row into the draft." and not _pending(d)


def test_open_whose_refresh_raises_once_the_queue_is_set_refuses_and_holds_nothing(app, hook, tmp_path):
    """Open's own refresh, after the queue is set and before the fresh draft's job began: one that raised left
    "Composing <name>: 0 row(s) done..." and every hold standing with nothing running (review of W1). Refused, said;
    nothing was discarded."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"the author's forest"}, FOREST, "forest one")
    before, h0 = _tree(d), D.history(d)
    one = tmp_path / "one.toml"
    one.write_text(RC.dumps([FOREST]), encoding="utf-8")
    asked, holds, run = [], [], InProcess()
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(one), on_hold=holds.append,
               ask=lambda title, text: asked.append(title) or True, sync=True)
    _flaky(bar, lambda: bar._queue is not None)
    bar.open_recipe()
    assert asked == ["Replace the draft?"]
    assert bar.status_lbl.text() == "Not opened: a reader holds it. The draft is as it was."
    assert _tree(d) == before and D.history(d) == h0 and run.argvs == [] and hook.seen == []
    _let_go(bar, holds)


def test_a_done_of_a_stopped_or_replaced_open_does_nothing(app, tmp_path):
    """The stop owns the draft: a done that comes for an open that has stopped -- or after another open began --
    runs nothing (it would commit its row into the stop's abort, or into the newer open's draft)."""
    game, src, _d = _draft(tmp_path)
    bar = _bar(game, src, tmp_path, InProcess(), sync=True)
    q = bar._queue = {"name": "one.toml", "rows": [], "done": 0}
    ran = []
    done = bar._composing(lambda *a: ran.append(a))
    q["failed"] = True
    done("stopped")
    del q["failed"]
    bar._queue = {"name": "two.toml", "rows": [], "done": 0}
    done("replaced")
    bar._queue = q
    done("live")
    bar._queue = None
    assert ran == [("live",)]


# ---------------------------------------------------------------- (a) a put-back callback that raises cancels cleanly
def test_a_put_back_step_that_raises_cancels_the_edit_on_the_worker_and_lets_the_bar_go(app, hook, monkeypatch,
                                                                                       tmp_path):
    """A lifted step whose row the writer cannot write (a null in its record: JSON has it, a recipe never does) is
    composed again on the new ground: dumps_one raised in the put-back's done, after its begin_step, leaving the edit
    open with nothing running. The edit is cancelled ON THE BAR'S WORKER -- the bar saying "Cancelling..." with no
    dead Cancel edit button meanwhile -- the draft exactly as it was, nothing pending, said, the bar let go."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    _put(d, [(1, 0)], {T10: b"mountain"}, FAR, "mountain two")
    _put(d, [(1, 0)], {T10: b"sunk"}, {**SINK, "made": None}, "sink three")
    before, h0 = _tree(d), D.history(d)
    holds, run = [], InProcess()
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=False)
    gate = _Gate(D.cancel_edit, lambda: bar._edit is not None and bar._edit.get("cancel") is not None)
    monkeypatch.setattr(D, "cancel_edit", gate)
    bar.select(0)
    bar.delete_btn.click()
    assert bar.holding()
    _pump(app, gate.entered.is_set)
    cancelling, button = bar.status_lbl.text(), not bar.cancel_btn.isHidden()
    gate.go.set()
    _pump(app, lambda: not bar.holding())
    assert gate.threads and gate.threads[0] is not threading.main_thread(), "the cancel ran on the window's thread"
    assert cancelling == f"Cancelling the delete of step 1, forest one: the draft goes back exactly as it was{ELLIPSIS}"
    assert not button, "a Cancel edit button that does nothing stood while the cancel ran"
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text == ("Not deleted: sink three (a step after it) could not be put back on top (a recipe value cannot be "
                    "empty (null)). The draft is exactly as it was."), text
    assert hook.seen == [] and run.argvs == []
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["steps"] == h0["steps"] and h["cursor"] == 3
    assert not _pending(d)
    _let_go(bar, holds)
    assert bar.undo_btn.isEnabled()


def test_a_put_back_runner_done_that_raises_later_cancels_the_edit(app, seam_watchdog, hook, tmp_path):
    """The put-back's world-fuse done, delivered LATER through worldforest._run_done as JobRunner delivers it."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    _put(d, [(1, 0)], {T10: b"mountain"}, FAR, "mountain two")
    _put(d, [(1, 0)], {T10: b"sunk"}, SINK, "sink three")
    before, h0 = _tree(d), D.history(d)
    holds, run = [], _Later()
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=False)
    bar._put_back_done = lambda *a: (_ for _ in ()).throw(RuntimeError("the job's words could not be read"))
    bar.select(0)
    bar.delete()
    _pump(app, lambda: not bar.holding())
    assert bar.status_lbl.text() == ("Not deleted: sink three (a step after it) could not be put back on top "
                                     "(RuntimeError: the job's words could not be read). The draft is exactly as it "
                                     "was.")
    assert len(run.argvs) == 1 and hook.seen == []
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["steps"] == h0["steps"] and not _pending(d)
    _let_go(bar, holds)


def test_an_in_game_step_whose_put_back_fails_is_cancelled_and_promoted_back(app, hook, monkeypatch, tmp_path):
    """An in-game step (rung C19): its promote came out of the game for the delete, so a put-back that fails must
    cancel the edit through the bar -- and the cancel promotes the recipe back. Dropping the edit instead left it
    open in the draft (the refresh never cancels an edit the game is owed a promote for) and the game without its
    steps."""
    _fake_mirror(monkeypatch)
    game, src, d = _draft3(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest one"}, _row(26, -26), "forest one")
    _step(d, [(1, 0)], {T10: b"mountain two"}, {**_row(90, -26, "mountain"), "made": None}, "mountain two")
    D.promote(d, game=game, log=lambda *a: None)
    live0, before, h0 = _tree(src), _tree(d), D.history(d)
    holds, run = [], InProcess()
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=True)
    bar.select(0)
    bar.delete()
    assert bar.status_lbl.text() == ("Not deleted: mountain two (a step after it) could not be put back on top (a "
                                     "recipe value cannot be empty (null)). The draft is exactly as it was. Promoted "
                                     "into Src again: the game shows it on its next world load."), \
        bar.status_lbl.text()
    assert [a[5] for a in run.argvs] == ["world-promote", "world-promote"] and "--revert" in run.argvs[0] \
        and "--revert" not in run.argvs[1]
    h = D.history(d)
    assert h["edit"] is None and h["promoted"] == 2 and h["steps"] == h0["steps"] and D.promote_owed(d) is None
    assert _tree(src) == live0 and _tree(d) == before and hook.seen == []
    _let_go(bar, holds)


@pytest.mark.parametrize("where", ["open", "accept"])
def test_a_card_that_raises_opening_or_accepting_its_step_cancels_the_edit(app, hook, monkeypatch, tmp_path, where):
    """The lift's done opens the step's card, and the card's Accept starts the put-back: one raising there left the
    edit open behind a card that never opened (or had closed), Undo, Save and Open hidden for good. Cancelled, said,
    the draft exactly as it was."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    _put(d, [(1, 0)], {T10: b"mountain"}, FAR, "mountain two")
    before, h0 = _tree(d), D.history(d)
    opened = []

    def on_edit(row, label):
        if where == "open":
            raise RuntimeError("the card could not be built")
        opened.append(row)
    holds = []
    bar = _bar(game, src, tmp_path, InProcess(), on_edit=on_edit, on_hold=holds.append, sync=True)
    bar.select(0)
    bar.edit_btn.click()
    if where == "accept":
        assert opened == [FOREST] and bar.holding()
        _put(d, [(0, 0)], {T00: b"forest moved"}, {**FOREST, "center": [30.0, -30.0]}, "forest moved")   # the Accept
        monkeypatch.setattr(D, "dirty_after", lambda *a: (_ for _ in ()).throw(PermissionError(13, "a reader holds it")))
        bar.edit_accepted()
        want = "Not edited: step 1, forest one: a reader holds it. The draft is exactly as it was."
    else:
        want = ("Not opened: step 1, forest one: RuntimeError: the card could not be built. The draft is exactly as it "
                "was.")
    assert bar.status_lbl.text() == want and bar.status_lbl.property("state") == "error"
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["steps"] == h0["steps"] and h["cursor"] == 2
    assert hook.seen == []
    _let_go(bar, holds)


def test_an_edit_whose_lift_cannot_begin_refuses_and_holds_nothing(app, hook, tmp_path):
    """The lift's own start: the tab's on_select raising (or the refresh) after the edit was set and before the lift
    began left the edit open with nothing running -- W1's class at the lift. Refused, said; nothing was lifted."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    before, h0 = _tree(d), D.history(d)

    def on_select(step):
        if step is None:
            raise RuntimeError("the view could not clear its mark")
    holds = []
    bar = _bar(game, src, tmp_path, InProcess(), on_select=on_select, on_hold=holds.append, sync=True)
    bar.select(0)
    assert bar.edit() is False                                           # (called, not clicked: a raise fails here)
    assert bar.status_lbl.text() == ("Not opened: step 1, forest one: RuntimeError: the view could not clear its mark. "
                                     "The draft is as it was.")
    assert _tree(d) == before and D.history(d) == h0 and hook.seen == []
    _let_go(bar, holds)


def test_a_tab_that_raises_after_an_edit_closed_is_said_and_holds_nothing(app, hook, tmp_path):
    """A put-back done that raises after its edit closed (the tab's on_select marking the edited step): nothing is
    held any more, so nothing is cancelled -- it is said, the edit standing as recorded."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    _put(d, [(1, 0)], {T10: b"mountain"}, FAR, "mountain two")
    armed = []

    def on_select(step):
        if armed and step is not None:
            raise RuntimeError("the view could not mark it")
    holds, opened = [], []
    bar = _bar(game, src, tmp_path, InProcess(), on_select=on_select, on_hold=holds.append,
               on_edit=lambda row, label: opened.append(row), sync=True)
    bar.select(0)
    armed.append(True)
    bar.edit()
    assert opened == [FOREST]
    _put(d, [(0, 0)], {T00: b"forest moved"}, {**FOREST, "center": [30.0, -30.0]}, "forest moved")   # the Accept
    bar.edit_accepted()
    assert bar.status_lbl.text() == "Step 1, forest one: its edit closed, then failed (RuntimeError: the view could " \
                                    "not mark it)."
    assert bar.status_lbl.property("state") == "error" and hook.seen == []
    h = D.history(d)
    assert h["edit"] is None and [s["label"] for s in h["steps"]] == ["forest moved", "mountain two"]
    _let_go(bar, holds)


def test_a_cancel_asked_while_a_failed_close_is_cancelled_is_not_refused(app, hook, monkeypatch, tmp_path):
    """A close that never began (its refresh raised once every step was back on top): the edit is cancelled, and a
    Cancel edit asked meanwhile finds the cancel on its way -- not "Not cancelled: ... it lands as it is", which it
    does not."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    before, h0 = _tree(d), D.history(d)
    holds = []
    bar = _bar(game, src, tmp_path, InProcess(), on_hold=holds.append, sync=False)
    _flaky(bar, lambda: bar._edit is not None and bar._edit.get("closing") and bar._edit.get("cancel") is None)
    gate = _Gate(D.cancel_edit, lambda: bar._edit is not None and bar._edit.get("cancel") is not None)
    monkeypatch.setattr(D, "cancel_edit", gate)
    bar.select(0)
    bar.delete()
    _pump(app, gate.entered.is_set)
    cancelling = bar.status_lbl.text()
    bar.cancel_edit()                                                    # (the card's Cancel edit, meanwhile)
    asked = bar.status_lbl.text()
    gate.go.set()
    _pump(app, lambda: not bar.holding())
    assert cancelling.startswith("Cancelling the delete of step 1, forest one") and asked == cancelling, asked
    assert bar.status_lbl.text() == "Not deleted: step 1, forest one: a reader holds it. The draft is exactly as it was."
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["steps"] == h0["steps"] and hook.seen == []
    _let_go(bar, holds)


# ---------------------------------------------------------------- an in-game step's chain (rung C19): guarded too
def test_a_revert_done_that_raises_puts_the_game_back_and_lets_go(app, seam_watchdog, hook, monkeypatch, tmp_path):
    """The in-game step's chain: a done of its revert job that raised (delivered LATER, as JobRunner delivers it) left
    ``_job`` and ``_prep`` set with nothing running, the bar wedged (review of W1, pre-existing). It ends the chain as
    a failed revert: the revert that went through is promoted back, the game as it was, said, the bar let go."""
    _fake_mirror(monkeypatch)
    game, src, d = _draft3(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest one"}, _row(26, -26), "forest one")
    D.promote(d, game=game, log=lambda *a: None)
    live0, h0 = _tree(src), D.history(d)
    holds, run = [], _Later(run=True)
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=False)
    real, calls = bar._revert_next, []

    def revert_next(draft):
        calls.append(draft)
        if len(calls) == 2:                                              # (the revert job's done: after it went through)
            raise RuntimeError("the draft could not be read")
        return real(draft)
    bar._revert_next = revert_next
    left = _flaky(bar, lambda: bar._job == "promote")                    # (and the promote back's own refresh)
    bar.select(0)
    bar.delete()
    assert bar.holding()
    _pump(app, lambda: not bar.holding())
    assert bar.status_lbl.text() == ("Not deleted: its promote could not be taken back out of the game (RuntimeError: "
                                     "the draft could not be read). Promoted into Src again: the game shows it on its "
                                     "next world load."), bar.status_lbl.text()
    assert [("--revert" in a) for a in run.argvs] == [True, False] and hook.seen == [] and left == [0]
    h = D.history(d)
    assert h["promoted"] == 1 and h["steps"] == h0["steps"] and h["edit"] is None and D.promote_owed(d) is None
    assert _tree(src) == live0 and bar._job is None and bar._prep is None
    _let_go(bar, holds)


def test_an_in_game_chain_whose_first_step_raises_leaves_the_game_and_the_draft_as_they_were(app, hook, monkeypatch,
                                                                                            tmp_path):
    """The chain's first, synchronous step (the promote it owes, on disk) refused: ``_prep`` was set with nothing
    running and the error went out of the click's slot. Ended as a failed revert, said."""
    _fake_mirror(monkeypatch)
    game, src, d = _draft3(tmp_path)
    _step(d, [(0, 0)], {T00: b"forest one"}, _row(26, -26), "forest one")
    D.promote(d, game=game, log=lambda *a: None)
    live0, h0 = _tree(src), D.history(d)
    holds, run = [], InProcess()
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=True)
    monkeypatch.setattr(D, "owe_promote", lambda *a: (_ for _ in ()).throw(PermissionError(13, "a reader holds it")))
    bar.select(0)
    bar.delete()                                                         # (called, not clicked: a raise fails here)
    assert bar.status_lbl.text() == ("Not deleted: its promote could not be taken back out of the game (a reader "
                                     "holds it). The game and the draft are as they were.")
    assert run.argvs == [] and D.history(d) == h0 and _tree(src) == live0 and hook.seen == []
    _let_go(bar, holds)


# ---------------------------------------------------------------- THE CALL-SITE LAW: every start site spends the guard
def _start_args(src):
    """Every ``self._steps.start(...)`` / ``self._runner.start(...)`` call in ``src``, as its top-level arguments."""
    for call in re.finditer(r"self\._(?:steps|runner)\.start\(", src):
        depth, i, cut, args = 1, call.end(), call.end(), []
        while depth:
            ch = src[i]
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            elif ch == "," and depth == 1:
                args.append(src[cut:i].strip())
                cut = i + 1
            i += 1
        args.append(src[cut:i - 1].strip())
        yield args


def test_every_start_in_the_compose_put_back_and_revert_chains_is_guarded():
    """A guard no start site spends is not a fix: the DONE of every step or job the opened recipe's chain starts is a
    ``_composing`` guard, every one an edit's lift or put-back starts a ``_putting_back`` guard, and the in-game
    chain's revert job a ``_reverting`` guard -- the done argument itself, not the guard named somewhere in the call
    (a guard moved onto the step's own fn left the done bare). Save the stop dones (``stopped``, ``taken_back``),
    whose first act is to let the queue go. A new start added without its guard fails here."""
    pytest.importorskip("PySide6", reason="GUI extra not installed")
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    chains = {"_composing": ("open_recipe", "_opened", "_next_row", "_row_snapshotted", "_row_done", "_row_recorded",
                             "_stop_open"),
              "_putting_back": ("_lift", "_put_back", "_put_back_stepped", "_put_back_done"),
              "_reverting": ("_revert_next",)}
    seen = 0
    for guard, names in chains.items():
        for name in names:
            src = re.sub(r"#[^\n]*", "", inspect.getsource(getattr(RecipeBar, name)))   # (a comment's parens)
            for args in _start_args(src):
                done = args[-1]
                if done in ("stopped", "taken_back"):
                    first = re.search(rf"def {done}\([^)]*\):\s*\n\s*([^\n]+)", src).group(1).strip()
                    assert first == "self._queue = None", f"{name}: {done} does not let the queue go first: {first!r}"
                elif done == "stepped":
                    assert re.search(rf"\bstepped = self\.{guard}\(", src), f"{name}: stepped is not a {guard} guard"
                else:
                    assert done.startswith(f"self.{guard}("), f"{name}: a start whose done is not a {guard} guard: " \
                                                              f"{done!r}"
                seen += 1
    assert seen == 15, seen                                              # (the sites themselves: none went missing)
    assert "self._reverting(" in inspect.getsource(RecipeBar._unpromote)  # (the chain's first, synchronous step too)

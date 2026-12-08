"""World-tab recipe fences, batch 9 tail (``world/recipe.py``, ``workspace/worldrecipe.py``): W1, the wedged World tab.

Open... discarded the author's draft, set the bar's queue and composed the recipe row by row. When anything in a
composing callback raised -- ``recipe.dumps_one`` refusing a hand-added ``made = 2024-05-01`` (TOML has dates, a
recipe row never holds one), a TOML ``nan`` in ``center`` -- ``worldforest._run_done`` handed the error to
sys.excepthook and nothing cleared the queue or closed the step ``draft.begin_step`` had opened: Undo, Redo, Save and
Open stayed disabled, the tab could not change folder, and the bar said "Composing <name>: 0 row(s) done, N to go..."
until the Workspace restarted. A lifted step's put-back had the same shape.

* (b) ``recipe.loads`` refuses a row value the writer cannot write -- a date, a time, a date-time, a table, nan or
  inf -- naming the table, the row and the key, so Open refuses such a recipe in words BEFORE it asks to replace the
  draft or touches it. The writer stays the recipe's own (a recipe value is never a date, by design).
* (a) every done of the compose chain and of an edit's lift and put-back is guarded at its start site: a failure
  stops that step cleanly -- an opened recipe's row taken back (``draft.abort_step``) with the rows before it kept,
  an edit cancelled (``draft.cancel_edit``) with the draft exactly as it was -- the queue cleared, every hold let go,
  and the bar says which row failed and why. Open, Undo and Save work at once.

Hermetic: every install and draft is a tmp tree (``_no_real_install`` and ``_pin`` close the real-install
fall-through), every job is in-process or scripted, and the unhandled-error hook is swapped on the importing module's
NAME (``worldforest.sys``), never process-wide. Offscreen: behaviour and words only, no geometry claim; every widget
is parked by ``qt_drain`` (THE GC-CHILD LAW)."""
from __future__ import annotations

import inspect
import os
import re
import sys
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from ff9mapkit.world import draft as D                                  # noqa: E402
from ff9mapkit.world import recipe as RC                                # noqa: E402

from .test_world_forestedit import _no_real_install  # noqa: E402,F401  (autouse: no real install)
from .test_worldcoast import _pin  # noqa: E402,F401  (autouse: the install guard)
from .test_worldrecipe import T00, T10, InProcess, _draft, _tree, _two_islands      # noqa: E402

FOREST = {"table": "forest", "center": [26.0, -26.0], "donor": "15,15"}
MOUNTAIN = {"table": "mountain", "center": [90.0, -26.0], "donor": "0,0"}
FAR = {"table": "mountain", "center": [1000.0, -1000.0], "donor": "0,0"}      # reads blocks far from (0, 0)
SINK = {"table": "sink", "at": [90.0, -26.0]}                                 # its window rings (1, 0): (0, 0) too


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


def _bar(game, src, tmp_path, runner, **kw):
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    kw.setdefault("ask", lambda *a: True)
    return RecipeBar(pick_palette("dark"), game_fn=lambda: game, source_fn=lambda: src, runner=runner,
                     drafts_root=tmp_path / "drafts", **kw)


def _pump(app, until, secs=60):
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


def test_open_refuses_an_unwritable_recipe_before_the_draft_is_asked_for_or_touched(app, hook, tmp_path):
    """THE ROW'S (b): Open... refuses the recipe in words before its "Replace the draft?" -- the author's draft is
    never deleted for a recipe that cannot compose -- and the bar stays usable."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"the author's forest"}, FOREST, "forest one")
    before, h0 = _tree(d), D.history(d)
    dated = tmp_path / "dated.toml"
    dated.write_text(RC.dumps([FOREST]) + "made = 2024-05-01\n", encoding="utf-8")
    asked, holds, run = [], [], InProcess()
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(dated), on_hold=holds.append,
               ask=lambda title, text: asked.append(title) or True, sync=True)
    bar.open_btn.click()
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text.startswith("Not opened: [[forest]] row 1 (step 1), key made: a recipe value cannot be a date "
                           "(2024-05-01).") and text.endswith("The draft is as it was."), text
    assert asked == [] and run.argvs == [], "the draft's replacement was asked for (or a row composed) first"
    assert _tree(d) == before and D.history(d)["steps"] == h0["steps"] and D.history(d)["cursor"] == 1
    _let_go(bar, holds)
    assert bar.undo_btn.isEnabled() and bar.save_btn.isEnabled() and hook.seen == []


# ---------------------------------------------------------------- (a) a composing callback that raises stops cleanly
def test_a_row_that_raises_while_composing_stops_the_open_and_lets_the_bar_go(app, hook, monkeypatch, tmp_path):
    """THE AUDIT'S REPRO with the library's refusal bypassed (anything else in the callback raising is the same
    path): the date row reaches dumps_one, after its begin_step. The open stops there, the step's snapshot taken
    back, the row before it kept as its own step, the queue cleared, every hold let go, and the bar says which row
    failed and why. Undo, Save and Open work at once. On the worker, as the Workspace runs it."""
    game = _two_islands(monkeypatch, tmp_path)
    src = game / "FF9CustomMap-world"
    monkeypatch.setattr(RC, "_check_rows", lambda doc: None)            # (b) off: the date reaches the compose
    dated, good, saved = tmp_path / "dated.toml", tmp_path / "good.toml", tmp_path / "saved.toml"
    dated.write_text(RC.dumps([FOREST, MOUNTAIN]) + "made = 2024-05-01\n", encoding="utf-8")
    good.write_text(RC.dumps([FOREST]), encoding="utf-8")
    holds, run, path = [], InProcess(), [dated]
    bar = _bar(game, src, tmp_path, run, open_path_fn=lambda: str(path[0]), save_path_fn=lambda default: str(saved),
               on_hold=holds.append, sync=False)
    bar.open_btn.click()
    assert bar.holding()
    _pump(app, lambda: not bar.holding())
    draft = tmp_path / "drafts" / "FF9CustomMap-world.draft"
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text.startswith(f"Stopped at row 2 of dated.toml, {RC.label(MOUNTAIN)}: it could not be composed (a "
                           "recipe value cannot be a date (2024-05-01)).") and "1 row before it" in text, text
    assert hook.seen == [], f"a done raised out to the excepthook: {hook.seen}"
    assert not (draft / D.HISTORY_DIR / D._PENDING).exists(), "the row's begin_step was left pending in the draft"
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


# ---------------------------------------------------------------- (a) a put-back callback that raises cancels cleanly
def test_a_put_back_step_that_raises_cancels_the_edit_and_lets_the_bar_go(app, hook, tmp_path):
    """A lifted step whose row the writer cannot write (a null in its record: JSON has it, a recipe never does) is
    composed again on the new ground: dumps_one raised in the put-back's done, after its begin_step, leaving the edit
    open with nothing running. The edit is cancelled -- the draft exactly as it was, nothing pending -- said, the bar
    let go. On the worker, as the Workspace runs it."""
    game, src, d = _draft(tmp_path)
    _put(d, [(0, 0)], {T00: b"forest"}, FOREST, "forest one")
    _put(d, [(1, 0)], {T10: b"mountain"}, FAR, "mountain two")
    _put(d, [(1, 0)], {T10: b"sunk"}, {**SINK, "made": None}, "sink three")
    before, h0 = _tree(d), D.history(d)
    holds, run = [], InProcess()
    bar = _bar(game, src, tmp_path, run, on_hold=holds.append, sync=False)
    bar.select(0)
    bar.delete_btn.click()
    assert bar.holding()
    _pump(app, lambda: not bar.holding())
    text = bar.status_lbl.text()
    assert bar.status_lbl.property("state") == "error", text
    assert text == ("Not deleted: sink three (a step after it) could not be put back on top (a recipe value cannot be "
                    "empty (null)). The draft is exactly as it was."), text
    assert hook.seen == [] and run.argvs == []
    h = D.history(d)
    assert _tree(d) == before and h["edit"] is None and h["steps"] == h0["steps"] and h["cursor"] == 3
    assert not (d / D.HISTORY_DIR / D._PENDING).exists()
    _let_go(bar, holds)
    assert bar.undo_btn.isEnabled()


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


# ---------------------------------------------------------------- THE CALL-SITE LAW: every start site spends the guard
def test_every_start_in_the_compose_and_put_back_chains_is_guarded():
    """A guard no start site spends is not a fix: every step or job the opened recipe's chain starts ends in a
    ``_composing`` done, and every one an edit's lift or put-back starts in a ``_putting_back`` done -- save the stop
    dones themselves (``stopped``, ``taken_back``: they let the bar go first). A new start added without it fails
    here."""
    from ff9mapkit.workspace.worldrecipe import RecipeBar
    chains = {"_composing(": ("open_recipe", "_opened", "_next_row", "_row_snapshotted", "_row_done", "_row_recorded"),
              "_putting_back(": ("_lift", "_put_back", "_put_back_stepped", "_put_back_done")}
    seen = 0
    for guard, names in chains.items():
        for name in names:
            src = re.sub(r"#[^\n]*", "", inspect.getsource(getattr(RecipeBar, name)))   # (a comment's parens)
            for call in re.finditer(r"self\._(?:steps|runner)\.start\(", src):
                depth, i = 1, call.end()                                 # the call's own argument text
                while depth:
                    depth += {"(": 1, ")": -1}.get(src[i], 0)
                    i += 1
                args = src[call.end():i - 1]
                last = args.rsplit(",", 1)[-1].strip()
                ok = guard in args or last in ("stopped", "taken_back") or (
                    last == "stepped" and f"stepped = self.{guard}" in src)
                assert ok, f"{name}: a start whose done is not guarded by {guard[:-1]}: {args!r}"
                seen += 1
    assert seen >= 13, seen                                              # (the sites themselves: none went missing)

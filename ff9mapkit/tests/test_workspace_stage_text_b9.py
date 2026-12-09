"""Fences for the stage_text lane of GUI audit batch 9's tail: the empty stages' messages read whole.

* E1 -- an empty stage says what would give it something to draw: the Behavior stage 'No positions to draw --
  behavior units bind to named [[npc]]s with pos.', the Cutscene stage 'Nothing to stage yet -- a cast member, a
  marker, or the player spawn gives this scene a floor.' Each was ONE line from a fixed scene point, so it ran
  past the stage's right edge and the sentence that tells the author what to add was cut: natively the
  Cutscene message painted x=31 to 813 in a 661 px stage at 150% (cut after 'gives'), and to 647 against 627 at
  125% on the default window's short stage; the Behavior message to 646 against 627 at 150% there.

  Batch 9's fixup had just built the mechanism for the Cutscene stage's 'N movement targets unresolved' placard:
  wrap the words to the room from where the text paints to the stage's right edge, as many lines as the stage's
  height holds (the last elided), the whole sentence in the tooltip. It is now the base stage's, ONE mechanism
  every screen-fixed stage text that is no name goes through (``StageCanvas._add_placard`` / ``_fit_placard``),
  spent by both empty messages and the honesty placard, and run first in every label pass -- a draw, a fit, a
  zoom step, a resize, a text-size step, a pan once it rests. The empty branch of each draw now runs that pass
  (it returned before it), so a text-size step re-judges the message too.

  The review of that fix: it held only at the empty stage's own fit. A stage reached its empty state through an
  ordinary same-field edit (removing the last placed unit re-renders with ``refit`` off) and kept the populated
  stage's zoom -- one post fits at the 3.0 cap -- so the message BEGAN past the stage's left edge, and the wrap
  cannot bring back a start that is already off the stage. So THE EMPTY STAGE STANDS AT ITS FIT
  (``StageCanvas._draw_empty``, both stages' one empty branch): every empty draw fits it (at once, or on the first
  real paint of a hidden tab), a resize fits it again, a zoom step leaves it there, and it shows no zoom hint for
  the zoom it refuses. Fenced from the canvas (emptied from a post at its fit, and from a spread field the author
  zoomed into until both scroll bars show -- where no viewport resize re-fits it behind the draw's back), from the
  Behavior doc's own Remove unit, from a hidden tab, natively through gui_snap's ``behavior:emptied``, and in the
  native census. Also fenced: a message elided on a short stage comes back whole when the stage grows, and every
  stage text reaches the scene through ``_label`` or ``_add_placard`` alone (an AST census of both modules).

THE GEOMETRY IS JUDGED BY THE SHARED ORACLE (tests/_stage_hint_oracle.py): where each text PAINTS, from each
item's own device transform, against the viewport -- never the stage's registry of placards. Offscreen widths
are fiction, so the offscreen fences only relate the live message to its own font and its own stage (each
stage is sized from the message's own one-line width); the real fonts are the two native children -- the
shipped surfaces through tools/gui_snap.py (``behavior:empty`` / ``cutscene:empty`` / ``behavior:emptied`` at
100/110/125/150 in the 1280 px window) and a census of stage sizes, resizes, dial steps and emptying edits. Each
is calibrated on the very stage it judges: with the fit turned off and the message one line again, or with the
populated stage's transform kept, as before, the oracle finds it past the edge.

Nothing here reads this machine: every game lookup lands on an EMPTY tmp game folder with the fall-through
closed (in the native children too), prefs are the root conftest's pin, and every widget a test builds is HELD
until qt_drain parks it (THE GC-CHILD LAW: a host rebound mid-test, or dropped by the test's own frame at its
return, was freed by refcount instead; the teardown hears any host that died first); the native children free
each stage through Qt's deferred delete.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

_TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(_TESTS))

from _stage_hint_oracle import placard_faults, placard_texts   # noqa: E402  (tests/ is on sys.path)

#: each empty stage's message, the words the author must be able to read whole
WORDS = {"behavior": "No positions to draw — behavior units bind to named [[npc]]s with pos.",
         "cutscene": "Nothing to stage yet — a cast member, a marker, or the player's start gives this scene a floor."}

# a [behavior] block whose units bind to [[npc]]s with no pos, and no [player]: nothing has a position (gui_snap's
# behavior:empty field, as the parsed dict); one narration scene in a field with nothing placed (cutscene:empty)
_UNPLACED = {"field": {"name": "UNPLACED", "id": 30992}, "npc": [{"name": "watch"}, {"name": "ward"}],
             "behavior": {"unit": [{"npc": n, "hp": 3, "branch": [{"do": {"hold_post": True}}]}
                                   for n in ("watch", "ward")]}}
_HOLLOW = {"field": {"name": "HOLLOW", "id": 30993},
           "cutscene": [{"requires_scenario": 100,
                         "steps": [{"say": "Dusk falls over an empty glen."}, {"wait": 30}]}]}
# ...and the same fields with something placed, keyed by how much (``_feed``): "one" -- a single post (Behavior), a
# single marker (Cutscene), each fit at the 3.0 zoom cap, where the empty scene is wider than any stage the window
# gives it; "spread" -- 'watch' patrolling 2000 x 1000 world units (Behavior), two markers as far apart (Cutscene),
# where four Ctrl+wheel notches in from the fit show both scroll bars, as the emptied scene still does: emptying
# toggles no scroll bar there, so no viewport resize re-fits the stage behind the draw's back
_PLACED = {"field": {"name": "UNPLACED", "id": 30992}, "npc": [{"name": "watch", "pos": [0, 0]}, {"name": "ward"}],
           "behavior": _UNPLACED["behavior"]}
_ONE_MARK = dict(_HOLLOW, marker=[{"name": "spot", "pos": [0, 0]}])
_SPREAD = {"field": {"name": "UNPLACED", "id": 30992},
           "npc": [{"name": "watch", "pos": [-1000, -500]}, {"name": "ward"}],
           "behavior": {"unit": [{"npc": "watch", "hp": 3,
                                  "branch": [{"do": {"patrol": [[-1000, -500], [1000, 500]]}}]},
                                 {"npc": "ward", "hp": 3, "branch": [{"do": {"hold_post": True}}]}]}}
_SPREAD_MARKS = dict(_HOLLOW, marker=[{"name": "sw", "pos": [-1000, -500]}, {"name": "ne", "pos": [1000, 500]}])
_FIELDS = {("behavior", None): _UNPLACED, ("behavior", "one"): _PLACED, ("behavior", "spread"): _SPREAD,
           ("cutscene", None): _HOLLOW, ("cutscene", "one"): _ONE_MARK, ("cutscene", "spread"): _SPREAD_MARKS}


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Every game lookup lands on an EMPTY tmp game folder, never the developer's install: the folder is made
    first (find_game_path trusts a path only when it exists) and the fall-through is closed
    (tests/test_worldforest.py's _no_real_install)."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    return game


def test_no_test_here_finds_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert Path(config.find_game_path()) == _no_real_install


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


#: every stage host a test built, held until qt_drain parks it: a host whose last name goes -- rebound mid-test, or the
#: test's own frame at its return -- is freed at once by refcount, its view -> scene -> items graph with it, in the
#: order chance gives (THE GC-CHILD LAW's hazard), never parked
_HOSTS = []
#: every held widget that died before qt_drain could park it (``_hold`` hears its ``destroyed``)
_DIED = []


def _hold(w, at):
    """Hold ``w`` (a top-level the test built) until the teardown's qt_drain parks it, and hear if it dies first."""
    w.destroyed.connect(lambda *_a: _DIED.append(at))
    _HOSTS.append(w)
    return w


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """THE GC-CHILD LAW: every widget a test built is parked by qt_drain, never left to a GC pass or to refcount --
    and none died on the way (``_hold`` hears each host's ``destroyed``)."""
    _DIED.clear()
    yield
    died = list(_DIED)
    qt_drain()                                     # parks every held host (_QT_PARKED holds it from here)
    _HOSTS.clear()
    assert not died, f"a stage host was destroyed before qt_drain parked it: {died}"


# ------------------------------------------------------------------------------------------------ the stages
def _host_stage(app, which, scale, size, *, placed=None):
    """A stage inside a host that carries the app's sheet at the dial (the chips' font comes from it), fed the real
    projection of a field with nothing placed (or ``placed``: "one", "spread" -- ``_FIELDS``), at its fit. The host
    is held until qt_drain parks it (``_hold``), and a test resizes the host it has, never builds a second over it."""
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    from ff9mapkit.workspace import style
    pal = pick_palette("nord")
    h = QWidget()
    h.setStyleSheet(style.qss(pal, scale=scale))
    _hold(h, f"{which} {scale}% {size}")
    lay = QVBoxLayout(h)
    lay.setContentsMargins(0, 0, 0, 0)
    c = (StageCanvas if which == "behavior" else CutsceneStage)(pal, scale=scale)
    lay.addWidget(c)
    h.resize(*size)
    h.show()
    app.processEvents()
    _feed(c, which, placed=placed, refit=True)
    app.processEvents()
    c._fit()
    return h, c


def _feed(c, which, *, placed, refit):
    """Feed the stage the real projection of the field: with nothing placed (``placed`` None), or ``_FIELDS``'s
    "one" / "spread"."""
    from ff9mapkit.workspace import behaviorscan, cutscenescan
    raw = _FIELDS[(which, placed)]
    if which == "behavior":
        m = behaviorscan.stage_model(raw)
        assert (m["bounds"] is None) is (placed is None), "premise: the field has a position exactly when placed"
        c.set_model(m, None, refit=refit)
    else:
        m = cutscenescan.stage_model(raw, 0)
        assert bool(m["markers"] or m["cast"] or m["obstacles"] or m["solids"] or m["player"]) is (
            placed is not None), "premise: the field has a point exactly when placed"
        c.set_scene(m, refit=refit)


def _ctrl_wheel(app, c, steps):
    """``steps`` Ctrl+wheel notches (in > 0, out < 0) through Qt's own delivery to the viewport, as the author's."""
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    vp = c.viewport()
    at = QPointF(vp.width() / 2, vp.height() / 2)
    for _ in range(abs(steps)):
        app.sendEvent(vp, QWheelEvent(at, at, QPoint(0, 0), QPoint(0, 120 if steps > 0 else -120),
                                      Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier,
                                      Qt.ScrollPhase.NoScrollPhase, False))
    app.processEvents()


def _ctrl_key(app, c, key):
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    app.sendEvent(c, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.ControlModifier))
    app.processEvents()


def _message(c):
    """The one placard an empty stage paints (read from the scene, oracle-style)."""
    ps = placard_texts(c)
    assert len(ps) == 1, f"an empty stage paints one message, not {[p['text'] for p in ps]}"
    return ps[0]


def _one_line_px(c, which):
    """How wide the message is on ONE line, at the font it paints in (the live widget's own font metrics)."""
    from PySide6.QtGui import QFontMetricsF
    return QFontMetricsF(_message(c)["item"].font()).horizontalAdvance(WORDS[which])


def _as_before(app, c, which):
    """The stage as it was before the fix -- the message one line, no fit -- judged by the oracle; then the fit put
    back and the stage judged again. Returns (the faults before, the faults after)."""
    msg = _message(c)["item"]
    c._fit_placard = lambda: None                  # an instance attribute over the method, taken off below
    try:
        msg.setText(WORDS[which])
        c._decollide_labels()
        was = placard_faults(c)[0]
    finally:
        del c._fit_placard
    c._decollide_labels()
    app.processEvents()
    return was, placard_faults(c)[0]


def _whole_inside(c, which, at):
    """The faults of an empty stage's message, in words: painted past the stage, or a word lost or cut."""
    faults, _v = placard_faults(c)
    p = _message(c)
    if p["text"].split() != WORDS[which].split():
        faults.append(f"the message reads {p['text']!r}, not the whole sentence")
    if p["tip"] != WORDS[which]:
        faults.append(f"the message's tooltip is {p['tip']!r}")
    return [f"{at}: {f}" for f in faults]


# --------------------------------------------------------------------------------------- E1, offscreen logic
@pytest.mark.parametrize("which", ["behavior", "cutscene"])
@pytest.mark.parametrize("scale", [100, 110, 125, 150])
@pytest.mark.parametrize("share", [0.75, 0.5])
def test_an_empty_stage_narrower_than_its_message_says_it_whole_inside_the_stage(app, which, scale, share):
    """The stage is cut to a share of the message's own one-line width (the live font's, so the relation holds
    whatever the font database measures): the message wraps to it and paints inside the stage, every word whole,
    the whole sentence in its tooltip. Calibrated on the same stage: one line, as before, it paints past the
    right edge -- and the fit puts it back clean."""
    h, c = _host_stage(app, which, scale, (800, 500))
    h.resize(int(_one_line_px(c, which) * share), 500)   # the same host, dragged narrow (an empty stage re-fits)
    app.processEvents()
    at = f"{which} {scale}% {c.viewport().width()}x{c.viewport().height()}"
    assert _whole_inside(c, which, at) == []
    assert "\n" in _message(c)["text"], f"{at}: premise -- the stage is too narrow for one line"
    was, after = _as_before(app, c, which)
    assert any("past the" in f for f in was), f"calibration: one line, as before, fits the stage {was}"
    assert after == [], f"{at}: the stage did not come back clean {after}"


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_resize_judges_the_empty_message_again(app, which):
    """Dragging the split narrower re-wraps the message to the room it has now, and wider again puts it back on
    one line -- the resize fits the empty stage again (it stands at its fit, StageCanvas._draw_empty), and the
    fit's label pass fits the message first."""
    h, c = _host_stage(app, which, 100, (800, 400))
    wide = int(_one_line_px(c, which) * 1.4)
    h.resize(wide, 400)
    app.processEvents()
    c._fit()
    assert "\n" not in _message(c)["text"], "premise: the wide stage holds the message on one line"
    assert _whole_inside(c, which, "wide") == []
    h.resize(int(wide * 0.45), 400)
    app.processEvents()
    assert "\n" in _message(c)["text"], "the narrowed stage kept the message on one line"
    assert _whole_inside(c, which, "narrowed") == []
    h.resize(wide, 400)
    app.processEvents()
    assert "\n" not in _message(c)["text"], "the widened stage kept the message wrapped"
    assert _whole_inside(c, which, "widened") == []


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_text_size_step_judges_the_empty_message_again(app, which):
    """A stage that holds the message on one line at 100%: turned to 150% the message grows past it, and the
    redraw the dial runs wraps it whole inside the stage (the empty branch returned before the label pass, so
    nothing re-judged it); back at 100% it is one line again."""
    h, c = _host_stage(app, which, 100, (800, 400))
    h.resize(int(_one_line_px(c, which) * 1.25), 400)
    app.processEvents()
    c._fit()
    assert "\n" not in _message(c)["text"], "premise: the stage holds the 100% message on one line"
    c.set_scale(150)
    app.processEvents()
    assert _one_line_px(c, which) > c.viewport().width(), "premise: at 150% one line is wider than the stage"
    assert "\n" in _message(c)["text"], "the dial step left the 150% message on one line"
    assert _whole_inside(c, which, "150%") == []
    c.set_scale(100)
    app.processEvents()
    assert "\n" not in _message(c)["text"], "back at 100% the message stayed wrapped"
    assert _whole_inside(c, which, "100%") == []


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_stage_too_short_for_every_line_elides_the_last_and_keeps_the_sentence_in_its_tooltip(app, which):
    """Too short and narrow for every line: the message paints inside the stage still, its first words first, the
    last line elided, the whole sentence in its tooltip (the honesty placard's own rule). And the stage grown
    roomy again gives back EVERY word, unelided: the fit re-wraps the whole sentence it was given, never the
    elided text the short stage painted (a fit that re-wrapped ``t.text()`` kept 'No positions t…' for good)."""
    h, c = _host_stage(app, which, 150, (800, 400))
    h.resize(int(_one_line_px(c, which) * 0.3), 90)     # the same host, squeezed
    app.processEvents()
    p = _message(c)
    assert placard_faults(c)[0] == []
    assert "…" in p["text"], f"premise: the short stage cannot hold every line {p['text']!r}"
    assert p["text"].split()[0] == WORDS[which].split()[0], "the message lost its first word"
    assert p["tip"] == WORDS[which]
    h.resize(800, 400)                                  # ...and roomy again
    app.processEvents()
    assert "…" not in _message(c)["text"], f"the grown stage kept the elision {_message(c)['text']!r}"
    assert _whole_inside(c, which, "grown") == []


def test_one_mechanism_fits_every_stage_text_that_is_no_name(app):
    """THE CALL-SITE LAW: every text a stage paints that is no name -- both empty messages and the Cutscene stage's
    honesty placard -- is fitted by the base stage's one mechanism; the Cutscene stage keeps no fit of its own.
    Judged from the scene: on a stage narrower than each text's one line, each top-level text wraps inside the
    stage and carries its whole sentence in its tooltip."""
    from ff9mapkit.workspace.behaviordoc import StageCanvas
    from ff9mapkit.workspace.cutscenedoc import CutsceneStage
    assert "_fit_placard" not in CutsceneStage.__dict__ and "_decollide_labels" not in CutsceneStage.__dict__, \
        "the Cutscene stage grew a placard fit of its own"
    assert "_fit_placard" in StageCanvas.__dict__
    h, c = _host_stage(app, "cutscene", 150, (800, 400))
    c.set_scene({"markers": [{"name": "sw", "x": -2000, "z": -1000}, {"name": "se", "x": 2000, "z": -1000}],
                 "obstacles": [], "solids": [], "player": None, "cast": [], "legs": [], "unresolved": 2,
                 "undrawn": {"place": [0, 1], "who": []}},
                refit=True)
    app.processEvents()
    c._fit()
    (p,) = placard_texts(c)                       # read from the scene, never the stage's registry
    assert p["item"].data(0) == "unresolved"
    from PySide6.QtGui import QFontMetricsF
    h.resize(int(QFontMetricsF(p["item"].font()).horizontalAdvance(p["tip"]) * 0.6), 400)
    app.processEvents()
    (p,) = placard_texts(c)
    assert "\n" in p["text"] and p["text"].split() == p["tip"].split() and p["tip"].startswith("Steps 0 and 1 are not drawn")
    assert placard_faults(c)[0] == []
    hosts = []                                    # each host held to the test's end: qt_drain parks it
    for which in WORDS:                           # and each empty message is one of the same placards
        hosts.append(_host_stage(app, which, 150, (300, 400)))
        e = hosts[-1][1]
        assert _one_line_px(e, which) > e.viewport().width(), f"premise: {which}'s one line is wider than the stage"
        assert _message(e)["item"].data(0) == "empty" and "\n" in _message(e)["text"]
        assert _whole_inside(e, which, which) == []


def test_every_stage_text_reaches_the_scene_through_a_name_or_a_placard():
    """THE CALL-SITE LAW, on the SOURCE: a stage text added any other way than ``StageCanvas._label`` (a name) or
    ``StageCanvas._add_placard`` (a message, a placard) would be ground for the names and the zoom hint (any
    top-level text is, :meth:`StageCanvas._placard_boxes`) but never FITTED -- one line from a fixed scene point
    again, run past the stage's edge, and invisible to every state this suite reaches. So in both stage modules
    every call that puts text in a scene sits in one of those two."""
    import ast
    import inspect
    from ff9mapkit.workspace import behaviordoc, cutscenedoc
    makers = {"addSimpleText", "addText", "QGraphicsSimpleTextItem", "QGraphicsTextItem"}
    hits = []
    for mod in (behaviordoc, cutscenedoc):
        class Scope(ast.NodeVisitor):
            def __init__(self):
                self.stack = []

            def _scope(self, node):
                self.stack.append(node.name)
                self.generic_visit(node)
                self.stack.pop()

            visit_ClassDef = visit_FunctionDef = visit_AsyncFunctionDef = _scope

            def visit_Call(self, node):            # noqa: N802 (ast.NodeVisitor)
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
                if name in makers:
                    hits.append((mod.__name__.rsplit(".", 1)[-1], ".".join(self.stack), name, node.lineno))
                self.generic_visit(node)

        Scope().visit(ast.parse(inspect.getsource(mod)))
    owners = {q for _m, q, _n, _ln in hits}
    assert owners == {"StageCanvas._label", "StageCanvas._add_placard"}, \
        f"a stage text reaches the scene around the placard fit: {sorted(hits)}"


# ------------------------------------------------------------- E1 (review): an emptied stage stands at its fit
def _judge_emptied(c, which, at):
    """An emptied stage's faults: its message's (``_whole_inside``), a stage that is not at its fit (fitting it
    again moves it: the transform is the empty stage's to keep, StageCanvas._draw_empty), scroll bars on a stage
    with nothing to scroll to, and a zoom hint naming a zoom step the empty stage refuses."""
    out = _whole_inside(c, which, at)
    if c.horizontalScrollBar().isVisible() or c.verticalScrollBar().isVisible():
        out.append(f"{at}: the empty stage shows scroll bars")
    if not c._hint.isHidden():
        out.append(f"{at}: the empty stage shows the zoom hint")
    zoom, centre = c.transform().m11(), c.mapToScene(c.viewport().rect().center())
    c._fit()                                       # the judge's own fit: nothing moves on a stage already at it
    moved = c.mapToScene(c.viewport().rect().center()) - centre
    if abs(c.transform().m11() - zoom) > 1e-9 or abs(moved.x()) > 1 or abs(moved.y()) > 1:
        out.append(f"{at}: the empty stage is not at its fit (zoom {zoom:.3f}, its fit {c.transform().m11():.3f})")
    return out


def _as_kept(app, c, transform):
    """The emptied stage as it was before the fix -- the populated stage's transform kept -- judged by the oracle
    before any event can re-fit it; then fitted back. Returns the faults it had."""
    c.setTransform(transform)
    c._decollide_labels()
    was = placard_faults(c)[0]
    c._fit()
    app.processEvents()
    return was


def _scroll_bars(c):
    return (c.horizontalScrollBar().isVisible(), c.verticalScrollBar().isVisible())


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
@pytest.mark.parametrize("scale", [100, 150])
@pytest.mark.parametrize("start", [("one", 0), ("spread", 4)], ids=["one-at-its-fit", "spread-zoomed-in"])
def test_a_stage_emptied_at_any_zoom_says_its_message_whole_inside_the_stage(app, which, scale, start):
    """The review's finding: a stage reaches its empty state through an ordinary same-field edit -- removing the
    last placed unit is a re-render with ``refit`` off -- and kept the populated stage's zoom. One post fits at the
    3.0 cap, where the empty scene is wider than the stage: its message began past the LEFT edge ('No positions to
    draw' off the stage, at x=-265 on the 615 px stage), with scroll bars, and neither a resize nor a dial step
    re-fitted. ``start`` is that post at its fit, or a spread field the author zoomed into four notches (Qt's own
    Ctrl+wheel delivery) until both scroll bars show -- where emptying toggles no scroll bar, so no viewport resize
    can re-fit the stage behind the draw's back: only the draw's own fit does. Now the empty stage stands at its
    fit: emptied, resized, turned to another rung, zoomed by the author (Ctrl+wheel in and out, Ctrl+1) -- every
    word paints inside the stage, no scroll bars, no zoom hint for a zoom it refuses, and fitting it again moves
    nothing. Calibrated on the same stage: with the populated transform kept, as before, the oracle finds the
    message past the stage's edge. (The narrowed stage is sized from the message's own one-line width, as every
    offscreen fence here: offscreen widths are fiction, so a px width could ask the fiction for more lines than it
    holds.)"""
    placed, zoom_in = start
    h, c = _host_stage(app, which, scale, (629, 260), placed=placed)
    _ctrl_wheel(app, c, zoom_in)
    kept, zoom, bars = c.transform(), c._zoom, _scroll_bars(c)
    if placed == "one":
        assert zoom >= 3.0, f"premise: one point fits at the cap ({zoom:.3f})"
    else:
        assert bars == (True, True), f"premise: the author's zoom shows both scroll bars ({zoom:.3f}, {bars})"
    _feed(c, which, placed=None, refit=False)        # the same-field re-render the doc runs after the edit
    app.processEvents()
    assert zoom * c.sceneRect().width() > c.viewport().width(), "premise: at the kept zoom the empty scene is wider"
    at = f"{which} {scale}% {placed}+{zoom_in}"
    assert _judge_emptied(c, which, f"{at} emptied") == []
    was = _as_kept(app, c, kept)
    assert any("past the" in f for f in was), f"calibration: the kept zoom showed no fault {was}"
    assert _judge_emptied(c, which, f"{at} fitted back") == []
    h.resize(int(_one_line_px(c, which) * 0.7), 260)   # the split dragged narrower than one line
    app.processEvents()
    assert "\n" in _message(c)["text"], f"{at}: premise -- the narrowed stage wraps the message"
    assert _judge_emptied(c, which, f"{at} narrowed") == []
    c.set_scale(250 - scale)                         # the dial turned (100 <-> 150)
    app.processEvents()
    assert _judge_emptied(c, which, f"{at} dial") == []
    _ctrl_wheel(app, c, 6)                           # the author zooms in on the empty stage...
    assert _judge_emptied(c, which, f"{at} ctrl+wheel in") == []
    _ctrl_wheel(app, c, -6)                          # ...and out
    assert _judge_emptied(c, which, f"{at} ctrl+wheel out") == []
    from PySide6.QtCore import Qt
    _ctrl_key(app, c, Qt.Key.Key_1)                  # ...and asks for 1:1
    assert _judge_emptied(c, which, f"{at} ctrl+1") == []
    _feed(c, which, placed=placed, refit=False)      # placed again: the zoom and its hint come back
    app.processEvents()
    z = c._zoom
    _ctrl_wheel(app, c, 1)
    assert c._zoom > z, "the re-populated stage refuses the author's zoom"
    assert c._chip_wanted(c._hint), "the re-populated stage still refuses its zoom hint"


@pytest.mark.parametrize("which", ["behavior", "cutscene"])
def test_a_stage_emptied_while_its_tab_is_hidden_is_at_its_fit_when_shown(app, which):
    """The same edit made while the stage's tab is hidden (an Editor-form edit or an undo re-feeds every doc): a
    hidden viewport is stale, so the draw owes the fit to the first real paint instead of fitting there. The author
    had zoomed in until both scroll bars showed, so emptying toggles none and no resize re-fits it on the way: shown
    again, the stage is at its fit and its message whole inside it."""
    h, c = _host_stage(app, which, 100, (629, 260), placed="spread")
    _ctrl_wheel(app, c, 4)
    assert _scroll_bars(c) == (True, True), f"premise: the author's zoom shows both scroll bars ({c._zoom:.3f})"
    h.hide()
    app.processEvents()
    _feed(c, which, placed=None, refit=False)
    app.processEvents()
    assert not c.isVisible(), "premise: the stage is hidden when it empties"
    h.show()
    app.processEvents()
    c.repaint()                                    # the first real paint pays the fit
    app.processEvents()
    assert _judge_emptied(c, which, f"{which} shown again") == []


@pytest.mark.parametrize("start", [("one", 0), ("spread", 8)], ids=["one-at-its-fit", "spread-zoomed-in"])
def test_removing_the_last_placed_unit_leaves_the_behavior_doc_s_stage_at_its_fit(app, start):
    """The doc's own path, not the canvas's: a field with one unit on a placed npc and one on an unplaced npc, the
    stage at its fit (one post: the 3.0 cap) -- or the placed unit patrolling a spread route, the author zoomed in
    until both scroll bars show; the author removes the placed unit (Remove unit -> the doc's re-render, ``refit``
    off). The empty message paints whole inside the stage at its fit, as the review's native repro through
    gui_snap's window found it did not ('No positions to draw -- behavior un' off the left edge). Calibrated: with
    the populated transform kept, as before, the oracle finds it past the edge."""
    import copy
    from ff9mapkit.editor.theme import pick_palette
    from ff9mapkit.workspace import style
    from ff9mapkit.workspace.behaviordoc import BehaviorDoc
    placed, zoom_in = start
    pal = pick_palette("nord")
    d = BehaviorDoc(pal)
    d.setStyleSheet(style.qss(pal, scale=100))
    _hold(d, "the behavior doc")
    d.resize(1000, 640)
    d.show()
    app.processEvents()
    d.show_field("HALFPLACED", copy.deepcopy(_FIELDS[("behavior", placed)]), None)
    app.processEvents()
    c = d.canvas
    c._fit()
    _ctrl_wheel(app, c, zoom_in)
    assert c._model["bounds"] is not None, "premise: the placed unit is on the stage"
    if placed == "one":
        assert c._zoom >= 3.0, f"premise: one post at the cap ({c._zoom:.3f})"
    else:
        assert _scroll_bars(c) == (True, True), f"premise: the author's zoom shows both scroll bars ({c._zoom:.3f})"
    kept = c.transform()
    d._selected_unit = "watch"
    d._remove_unit()
    app.processEvents()
    assert [u["npc"] for u in d._raw["behavior"]["unit"]] == ["ward"], "premise: only the unplaced unit is left"
    assert c._model["bounds"] is None, "premise: the stage is empty"
    assert _judge_emptied(c, "behavior", f"removed ({placed}+{zoom_in})") == []
    was = _as_kept(app, c, kept)
    assert any("past the" in f for f in was), f"calibration: the kept zoom showed no fault {was}"


# ------------------------------------------------------------------------------------------ the native fences
def _native(code, *args, timeout=900):
    """Run ``code`` in a child on the NATIVE platform (offscreen stubs the font DB), cwd the kit, TEMP inside the
    test's tmp folder. Skips where no native Qt platform comes up."""
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", code, *map(str, args)], capture_output=True, timeout=timeout,
                       env=env, cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-1500:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    out = json.loads(lines[-1])
    if out["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({out['platform']})")
    assert Path(out["file"]).resolve().is_relative_to(pkg_root)
    return out


#: what the children judge against, handed over as their second argument (a child imports no test module: this
#: one sets QT_QPA_PLATFORM=offscreen at import, which would take the child's native fonts away)
_CHILD_DATA = json.dumps([WORDS, _UNPLACED, _HOLLOW, _SPREAD, _SPREAD_MARKS])

# The pins every child takes before it imports the kit: the game is an EMPTY tmp folder with the fall-through
# closed, the deploy state answers "no game", TEMP and LOCALAPPDATA are inside the test's tmp folder.
_CHILD_PINS = r'''
import json, os, sys, tempfile
from pathlib import Path
os.environ.pop("QT_QPA_PLATFORM", None)
TMP = Path(sys.argv[1])
for var in ("TEMP", "TMP"):
    os.environ[var] = str(TMP)
tempfile.tempdir = None
os.environ["LOCALAPPDATA"] = str(TMP / "localappdata")
(TMP / "game").mkdir(exist_ok=True)
os.environ["FF9_GAME_PATH"] = str(TMP / "game")
for var in ("FF9_MOD_FOLDER", "FF9_REPO"):
    os.environ.pop(var, None)
sys.path.insert(0, os.getcwd())
sys.path.insert(0, "tests")
from ff9mapkit import config
config._read_user_config = lambda: {}
for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
    setattr(config, probe, lambda: [])
from ff9mapkit.editor import jobs
jobs.detect_game_mod = lambda repo_root=None: None
jobs.detect_deploy_target = lambda repo_root=None: ("FF9CustomMap", None)
(TMP / "scroll_out").mkdir(exist_ok=True)
jobs.scroll_out_dir = lambda repo_root: TMP / "scroll_out"
from _stage_hint_oracle import hint_faults, placard_faults, placard_texts
WORDS, _UNPLACED, _HOLLOW, _SPREAD, _SPREAD_MARKS = json.loads(sys.argv[2])


def judge(c, which, at):
    """Every fault of an empty stage's message, in words; and the message as it paints. An empty stage stands at
    its fit, so it shows no scroll bar and no zoom hint (it refuses a zoom step)."""
    out = [f"{at}: {f}" for f in placard_faults(c)[0]]
    out += [f"{at}: {f}" for f in hint_faults(c)[0]]
    if c.horizontalScrollBar().isVisible() or c.verticalScrollBar().isVisible():
        out.append(f"{at}: the empty stage shows scroll bars")
    if not c._hint.isHidden():
        out.append(f"{at}: the empty stage shows the zoom hint")
    ps = placard_texts(c)
    if len(ps) != 1:
        return out + [f"{at}: {len(ps)} messages"], None
    p = ps[0]
    if p["text"].split() != WORDS[which].split():
        out.append(f"{at}: the message reads {p['text']!r}")
    if p["tip"] != WORDS[which]:
        out.append(f"{at}: the tooltip reads {p['tip']!r}")
    zoom, centre = c.transform().m11(), c.mapToScene(c.viewport().rect().center())
    c._fit()                                     # the judge's own fit, last: nothing moves on a stage already at it
    moved = c.mapToScene(c.viewport().rect().center()) - centre
    if abs(c.transform().m11() - zoom) > 1e-9 or abs(moved.x()) > 1 or abs(moved.y()) > 1:
        out.append(f"{at}: the empty stage is not at its fit (zoom {zoom:.3f}, its fit {c.transform().m11():.3f})")
    return out, p


def as_before(c, which):
    """The faults with the message one line and no fit, as before the fix; then the fit put back."""
    item = placard_texts(c)[0]["item"]
    c._fit_placard = lambda: None
    item.setText(WORDS[which])
    c._decollide_labels()
    was = placard_faults(c)[0]
    del c._fit_placard
    c._decollide_labels()
    return was


def as_kept(c, transform):
    """The faults of an emptied stage with the populated stage's transform kept, as before the fix -- judged before
    any event can fit it again; then the fit put back."""
    c.setTransform(transform)
    c._decollide_labels()
    was = placard_faults(c)[0]
    c._fit()
    return was
'''

# The shipped surfaces, built by tools/gui_snap.py itself (its pinned prefs, its demo fields, its 1280 px window),
# each measured where gui_snap would grab it -- its _grab is swapped in the CHILD for the measurement (nothing is
# written).
_SNAP_CHILD = _CHILD_PINS + r'''
import importlib.util
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("gui_snap", str(Path(os.getcwd()).parent / "tools" / "gui_snap.py"))
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)                      # native or nothing: it refuses offscreen
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.workspace import behaviordoc
seen, SCALE, KEPT = {}, [100], {}
_remove_unit = behaviordoc.BehaviorDoc._remove_unit


def _remove_noting_the_zoom(self):
    """behavior:emptied's Remove unit, the populated stage's transform noted first (the calibration's 'before')."""
    KEPT["transform"], KEPT["zoom"] = self.canvas.transform(), self.canvas._zoom
    _remove_unit(self)


behaviordoc.BehaviorDoc._remove_unit = _remove_noting_the_zoom     # a plain Python method, in this child only


def measure(ctx, name, w):
    which, state = name.split("-")[0], name.split("-")[1] if "-" in name else ""
    key = f"{which}:{state} {SCALE[0]}"
    if name not in ("behavior-empty", "cutscene-empty", "behavior-emptied") or key in seen:
        return
    gs._settle()
    c = w.cutscene_doc.canvas if which == "cutscene" else w.behavior_doc.canvas
    faults, p = judge(c, which, f"{which}:{state} {SCALE[0]}%")
    m = {"faults": faults, "stage": [c.viewport().width(), c.viewport().height()],
         "lines": p["text"].count("\n") + 1 if p else 0}
    if state == "emptied":
        m["kept_zoom"] = KEPT["zoom"]
        m["before"] = as_kept(c, KEPT["transform"])
    else:
        m["before"] = as_before(c, which)
    m["after"] = placard_faults(c)[0]
    seen[key] = m


gs._grab = measure                               # the child's own module name: no PNG, no report
for s in (100, 110, 125, 150):
    SCALE[0] = s
    ctx = gs._Ctx(SimpleNamespace(theme="nord", scale=s, guided="guided", width=1280, height=850,
                                  out=str(TMP / "snaps")))
    gs.snap_behavior(ctx, "empty")
    gs.snap_cutscene(ctx, "empty")
    gs.snap_behavior(ctx, "emptied")
print(json.dumps({"platform": gs.app.platformName(), "file": ff9mapkit.__file__, "seen": seen}))
'''


def test_the_shipped_empty_stages_read_whole_at_every_rung_natively(tmp_path):
    """Natively, through tools/gui_snap.py in the 1280 px nord window -- ``behavior:empty``, ``cutscene:empty`` and
    ``behavior:emptied`` (the one placed unit removed, as the author would) at 100/110/125/150%: each empty stage's
    message paints inside the stage, every word whole, the whole sentence in its tooltip, with no scroll bar and no
    zoom hint. Calibrated on the same stages: one line, as before, the message ran past the stage's right edge at
    150% on both empty stages (the reported defect); with the post's zoom kept, as before, the emptied stage's
    message began past its left edge at every rung (the review's repro); and the fit put each back."""
    out = _native(_SNAP_CHILD, tmp_path, _CHILD_DATA)
    seen = out["seen"]
    assert set(seen) == {f"{k} {s}" for k in ("behavior:empty", "cutscene:empty", "behavior:emptied")
                         for s in (100, 110, 125, 150)}, seen
    for k, m in seen.items():
        assert m["faults"] == [], f"{k} on a {m['stage']} stage: {m['faults']}"
        assert m["after"] == [], f"{k}: the stage did not come back clean {m['after']}"
    for k in ("behavior:empty 150", "cutscene:empty 150"):
        assert any("past the" in f for f in seen[k]["before"]), f"calibration: one line fits {k} {seen[k]}"
        assert seen[k]["lines"] >= 2, f"calibration: {k} wrapped {seen[k]}"
    for s in (100, 110, 125, 150):
        m = seen[f"behavior:emptied {s}"]
        assert m["kept_zoom"] >= 3.0, f"premise: the one post fit at the cap {m}"
        assert any("past the" in f and "paints at (-" in f for f in m["before"]), \
            f"calibration: the post's zoom kept, the {s}% message began inside the stage {m}"


# A census with real fonts: both empty stages, the four rungs, five stage sizes (the default window's short stages
# and two narrow ones), each judged at its fit, dragged narrower and wider, then turned to another rung. Every
# stage is destroyed through Qt's own deferred delete before the next is built, and the child reports how many
# are still alive at the end.
_CENSUS_CHILD = _CHILD_PINS + r'''
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication
app = QApplication([])


def feed(c, which, placed, refit):
    if which == "behavior":
        c.set_model(behaviorscan.stage_model(_SPREAD if placed else _UNPLACED), None, refit=refit)
    else:
        c.set_scene(cutscenescan.stage_model(_SPREAD_MARKS if placed else _HOLLOW, 0), refit=refit)


def ctrl_wheel(c, steps):
    vp = c.viewport()
    at = QPointF(vp.width() / 2, vp.height() / 2)
    for _ in range(steps):                                              # Qt's own delivery, as the author's
        app.sendEvent(vp, QWheelEvent(at, at, QPoint(0, 0), QPoint(0, 120), Qt.MouseButton.NoButton,
                                      Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.NoScrollPhase, False))
    app.processEvents()


print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan, cutscenescan, style
from ff9mapkit.workspace.behaviordoc import StageCanvas
from ff9mapkit.workspace.cutscenedoc import CutsceneStage
from ff9mapkit.workspace.shell import _apply_app_theme
pal = theme.pick_palette("nord")
_apply_app_theme(app, pal)
NEXT = {100: 150, 110: 125, 125: 100, 150: 110}
bad, before, kept_before, both_bars, wrapped, cases = [], [], [], 0, 0, 0
for which in ("behavior", "cutscene"):
    for scale in (100, 110, 125, 150):
        for w, h in ((629, 181), (663, 236), (711, 236), (420, 181), (360, 300)):
            app.setStyleSheet(style.qss(pal, "comfortable", scale))
            c = (StageCanvas if which == "behavior" else CutsceneStage)(pal, scale=scale)
            c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
            c.resize(w, h)
            c.show()
            app.processEvents()
            feed(c, which, False, True)
            app.processEvents()
            c.repaint()                                                 # the first paint runs the pending fit
            app.processEvents()
            at = f"{which} {scale}% {w}x{h}"
            steps = [(at, None)] + [(f"{at} -> {nw}x{nh}", (nw, nh)) for nw, nh in ((w - 100, h), (w + 120, h + 80))]
            for label, size in steps:
                if size:
                    c.resize(*size)                                     # the split dragged both ways
                    app.processEvents()
                cases += 1
                faults, p = judge(c, which, label)
                bad.extend(faults)
                wrapped += bool(p and "\n" in p["text"])
                if size is None and any("past the" in f for f in as_before(c, which)):
                    before.append(label)
                    bad.extend(f"{label} (fit put back): {f}" for f in placard_faults(c)[0])
            app.setStyleSheet(style.qss(pal, "comfortable", NEXT[scale]))
            c.set_scale(NEXT[scale])                                    # the dial turned
            app.processEvents()
            cases += 1
            faults, p = judge(c, which, f"{at} -> {NEXT[scale]}%")
            bad.extend(faults)
            feed(c, which, True, True)                                  # a spread field, at its fit...
            app.processEvents()
            c.repaint()
            app.processEvents()
            ctrl_wheel(c, 8)                                            # ...zoomed in by the author...
            kept = c.transform()
            both_bars += c.horizontalScrollBar().isVisible() and c.verticalScrollBar().isVisible()
            feed(c, which, False, False)                                # ...and emptied by a same-field edit
            app.processEvents()
            label = f"{at} -> {NEXT[scale]}% emptied"
            cases += 1
            faults, p = judge(c, which, label)
            bad.extend(faults)
            if any("past the" in f for f in as_kept(c, kept)):
                kept_before.append(label)
                bad.extend(f"{label} (fit put back): {f}" for f in placard_faults(c)[0])
            c.hide()
            c.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
alive = sum(isinstance(x, StageCanvas) for x in app.topLevelWidgets())
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "bad": bad, "before": before,
                  "kept_before": kept_before, "both_bars": both_bars, "wrapped": wrapped, "cases": cases,
                  "alive": alive}))
'''


def test_the_empty_messages_read_whole_across_stage_sizes_drags_and_dial_steps_natively(tmp_path):
    """Real fonts: both empty stages at 100/110/125/150%, in the default window's short stages and two narrow
    ones, each at its fit, dragged narrower and wider, turned to another rung, then given a spread field, zoomed in
    eight notches by the author (both scroll bars showing, so emptying toggles none and no viewport resize re-fits)
    and emptied again by a same-field edit (200 judgements). After every step the message paints inside the stage,
    every word whole, the whole sentence in its tooltip, with no scroll bar and no zoom hint (an empty stage stands
    at its fit). The census is not vacuous: one line, as before, the message ran past the edge on the reported
    stages (Behavior 150% at 629x181, Cutscene 125% at 629x181 and 150% at 663x236) and on the narrow ones, and
    the fit wrapped it on many; with the zoomed-in field's transform kept, as before, every emptied stage's message
    ran past its edge. It leaves no stage alive behind it (THE GC-CHILD LAW)."""
    out = _native(_CENSUS_CHILD, tmp_path, _CHILD_DATA)
    assert out["cases"] == 200
    assert out["bad"] == [], "\n".join(out["bad"][:40])
    for k in ("behavior 150% 629x181", "cutscene 125% 629x181", "cutscene 150% 663x236", "behavior 125% 360x300"):
        assert k in out["before"], f"calibration: one line, as before, fit {k}: {out['before']}"
    assert out["both_bars"] == 40, f"premise: the author's zoom showed both scroll bars on every stage {out}"
    assert len(out["kept_before"]) == 40, f"calibration: a kept zoom left the emptied message whole {out['kept_before']}"
    assert out["wrapped"] >= 30, f"calibration: the fit wrapped too few messages {out}"
    assert out["alive"] == 0, f"{out['alive']} stages are still alive at the census's end"

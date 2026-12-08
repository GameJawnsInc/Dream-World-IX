"""Fences for the Behavior + Cutscene lane of GUI audit batch 7.

* B1 -- a stage click in Simulate (``Sim.move_player``) replayed the timeline from tick 0 on the GUI
  thread (~0.6 s at five minutes, growing with the tick). It now restarts from the nearest checkpoint
  before the move; the fence counts the steps a late click costs and proves the history equals a replay
  from boot, move for move.
* B2 -- the ladder's up/down arrows were live at the ends (a dirty dot, an undo step and a closed branch
  editor for a no-op); Esc did not cancel a stage drag; ``_ask_unit_dialog`` left its dialog alive.
* B3 -- near / any_near / near_point rings were drawn as circles over a Chebyshev-square test.
* B4 -- the stage's label tier step, offsets and handle sizes were fixed px under fonts that follow the
  text-size dial, so labels overprinted at 250-300%.
* B5 -- the Behavior instruments' plain QPushButtons were cut in a narrow docked Inspector (measured in a
  NATIVE child: offscreen fonts are fiction for widths).
* C1 -- Ctrl+Return applies the open step, and the scene settings card, through their own Apply.
* C2 -- the storyboard re-resolved every animation name (~13 ms each, measured) on every refresh.

Offscreen except the one native child. Every field lives in memory or under ``tmp_path``; the game folder
is an empty tmp dir with the find_game_path fall-through closed; prefs are pinned by the root conftest.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPointF, Qt, QTimer                    # noqa: E402
from PySide6.QtTest import QTest                                         # noqa: E402
from PySide6.QtWidgets import (                                          # noqa: E402
    QApplication, QGraphicsEllipseItem, QGraphicsRectItem, QInputDialog, QPushButton,
)

from ff9mapkit.editor.theme import pick_palette                          # noqa: E402
from ff9mapkit.workspace import behaviorscan, behaviorsim, cutscenescan  # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc, StageCanvas     # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc                  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from test_behaviordoc import demo_raw                                    # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _no_real_install(tmp_path, monkeypatch):
    """Nothing here should look for the game; if anything does, it lands on an EMPTY tmp folder (made
    first -- find_game_path trusts only a path that exists) with the fall-through closed."""
    from ff9mapkit import config
    game = tmp_path / "game"
    game.mkdir()
    monkeypatch.setenv("FF9_GAME_PATH", str(game))
    monkeypatch.setattr(config, "_read_user_config", lambda: {})
    for probe in ("_registry_candidates", "_steam_library_candidates", "_fallback_candidates"):
        monkeypatch.setattr(config, probe, lambda: [])
    return game


def test_the_suite_never_reaches_the_real_install(_no_real_install):
    from ff9mapkit import config
    assert config.find_game_path(None) == _no_real_install.resolve()


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    for w in QApplication.topLevelWidgets():
        for name in ("_sim_timer", "_resweep_timer", "_restage_timer", "_balance_timer"):
            t = getattr(w, name, None)
            if t is not None:
                try:
                    t.stop()
                except RuntimeError:
                    pass
    qt_drain()


@pytest.fixture
def edoc(app):
    edits = []
    d = BehaviorDoc(pick_palette("mist"), on_edit=lambda m, lab: edits.append((m, lab)))
    d._edits = edits
    yield d
    d._sim_timer.stop()
    d._resweep_timer.stop()
    d.hide()


def _scene_items(canvas, tag):
    return [it for it in canvas._scene.items() if it.data(0) == tag]


# ================================================================== B1: a late stage click
def _busy_field():
    """Every kind of stepping state the sim keeps outside its history, kept BUSY the whole run: a
    cooldown chase, an event cooldown on an alternator, a patrol's waypoint, swing phases (b swings at a
    for as long as they share ground, and at c until c dies), a seeded wander's stream, a once flee, a
    die counter, a drift lane and a timer."""
    return {
        "player": {"spawn": [0, 0]},
        "npc": [{"name": "a", "pos": [1000, 0]}, {"name": "b", "pos": [-200, 0]},
                {"name": "c", "pos": [0, 450]}],
        "marker": [{"name": "loop", "path": [[0, 0], [400, 0], [400, 400]], "closed": True}],
        "behavior": {
            "timer": 600, "counters": ["n", "hits"],
            "alternators": [{"name": "blink", "frames": 47}],
            "drift": [{"counter": "n", "by": 1, "clamp": [0, 50], "every": 19}],
            "unit": [
                {"npc": "a", "hp": 9999, "branch": [
                    {"when": [{"near": ["player", 600]}], "do": {"chase": "player", "speed": 40},
                     "cooldown": 90},
                    {"when": [{"flag": "blink"}], "do": {"announce": "blink"}, "cooldown": 60},
                    {"do": {"patrol": "loop", "speed": 30}}]},
                {"npc": "b", "hp": 3, "branch": [
                    {"when": [{"near": ["c", 300]}], "do": {"swing_at": "c", "damage": 1, "interval": 97}},
                    {"when": [{"near": ["a", 300]}], "do": {"swing_at": "a", "damage": 1, "interval": 40}},
                    {"do": {"wander": [200, 200], "radius": 300, "seed": 7, "every": 45, "speed": 20}}]},
                {"npc": "c", "hp": 6, "branch": [
                    {"when": [{"hp_le": 0}], "do": {"die": "hits"}},
                    {"when": [{"near": ["player", 400]}],
                     "do": {"flee": "player", "to": [[0, 1500], [800, 800]]}, "once": True},
                    {"do": {"hold_post": True}}]},
            ]},
    }


def _replayed_from_boot(raw, moves, upto, monkeypatch):
    """The reference: the same moves, each replayed from tick 0 (no checkpoint is ever taken)."""
    with monkeypatch.context() as m:
        m.setattr(behaviorsim, "CHECKPOINT_EVERY", 10 ** 9, raising=False)
        ref = behaviorsim.Sim(raw)
        for t, x, z in moves:
            ref.move_player(t, x, z)
        ref.run_to(upto)
    return ref


def _counted_steps(sim):
    calls = []
    real = sim._step

    def step(t):
        calls.append(t)
        real(t)
    sim._step = step                               # an instance attribute: only this sim counts
    return calls


@pytest.mark.parametrize("raw_fn", [demo_raw, _busy_field], ids=["demo", "busy"])
def test_a_late_stage_click_replays_one_second_not_the_timeline(raw_fn, monkeypatch):
    """B1: move the sim player at tick 6000 (200 s in): the click costs at most one second of steps
    (it cost all 6000), and the timeline that results is the one a replay from boot gives."""
    raw = raw_fn()
    sim = behaviorsim.Sim(raw)
    sim.run_to(6200)
    calls = _counted_steps(sim)
    sim.move_player(6000, 350, -120)
    assert len(calls) <= behaviorsim.TICKS_PER_SEC, f"a click at tick 6000 stepped {len(calls)} ticks"
    assert sim.head == 6000
    ref = _replayed_from_boot(raw, [(6000, 350, -120)], 6000, monkeypatch)
    assert sim._history == ref._history[:6001]
    assert [vars(e) for e in sim.events] == [vars(e) for e in ref.events]


@pytest.mark.parametrize("raw_fn", [demo_raw, _busy_field], ids=["demo", "busy"])
def test_moves_on_and_around_the_checkpoints_match_a_replay_from_boot(raw_fn, monkeypatch):
    """The edges: a move before the first checkpoint, on one, just past one, then a later and an EARLIER
    move (the earlier one drops the later from the timeline), each followed by more running. Between
    them the two fields keep the restored state live: a checkpoint that forgets a unit's position, hp,
    waypoint, feed, wander target / timer / stream, mirror or alive flag, the cooldowns, the swing phases,
    the last selections or the event log was measured to split from the boot replay here (the once
    latches have their own fence below)."""
    raw = raw_fn()
    sim = behaviorsim.Sim(raw)
    moves = []
    for t, x, z, run in ((7, 500, 0, 200), (30, -300, 200, 400), (31, 900, 900, 700),
                         (61, 0, 300, 1500), (1234, 200, -50, 2000), (900, -600, 100, 1600)):
        sim.run_to(max(t, sim.head))
        sim.move_player(t, x, z)
        moves = [mv for mv in moves if mv[0] <= t] + [(t, x, z)]
        sim.run_to(run)
        ref = _replayed_from_boot(raw, moves, run, monkeypatch)
        assert sim._history == ref._history, f"the timeline split from a boot replay after a move at {t}"
        assert [vars(e) for e in sim.events] == [vars(e) for e in ref.events]
        assert sim.player_moves == ref.player_moves


def test_a_rewind_to_before_a_once_latch_unlatches_it(monkeypatch):
    """A once latch set in the old timeline must not survive a move that lands before it: the player
    left d's box at 100 (latched: the hold never selects again); a move at 95 keeps them in it, so in
    the new timeline the latch never happened."""
    raw = {"player": {"spawn": [0, 0]}, "npc": [{"name": "d", "pos": [0, 0]}],
           "behavior": {"unit": [{"npc": "d", "hp": 1, "branch": [
               {"when": [{"near": ["player", 400]}], "do": {"hold_post": True}, "once": True},
               {"do": {"walk_to": [1000, 0]}}]}]}}
    sim = behaviorsim.Sim(raw)
    sim.run_to(100)
    sim.move_player(100, 2000, 0)
    sim.run_to(300)
    assert sim.at(300)["units"]["d"]["sel"] == 1, "the latch this fence rewinds never happened"
    sim.move_player(95, 100, 0)
    sim.run_to(300)
    ref = _replayed_from_boot(raw, [(95, 100, 0)], 300, monkeypatch)
    assert sim._history == ref._history
    assert sim.at(300)["units"]["d"]["sel"] == 0, "the old timeline's once latch survived the rewind"


def test_the_doc_stage_click_spends_the_checkpoints(edoc, monkeypatch):
    """B1's call site: Simulate, scrub to 200 s, click the stage -- the doc's own move path."""
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    edoc.sim_btn.setChecked(True)
    edoc._sim_show(6000)
    calls = _counted_steps(edoc._sim)
    edoc.canvas.on_sim_click(420, 60)              # what a stage press in sim mode calls
    assert len(calls) <= behaviorsim.TICKS_PER_SEC, f"the click stepped {len(calls)} ticks"
    assert edoc._sim_pos == 6000 and edoc._sim.player_at(6000) == (420.0, 60.0)
    ref = _replayed_from_boot(raw, [(6000, 420, 60)], 6000, monkeypatch)
    assert edoc._sim._history == ref._history[:6001]


# ================================================================== B2: the ends, Esc, the dialog
def _rowtool(ladder, tip, n):
    hits = [b for b in ladder.findChildren(QPushButton) if b.accessibleName() == f"{tip} — branch {n}"]
    assert len(hits) == 1, (tip, n)
    return hits[0]


def test_the_end_arrows_are_disabled_and_say_why(edoc):
    edoc.show_field("BGLADE", demo_raw(), None)
    n = len(behaviorscan.ladder_model(edoc._raw, "watchman"))
    up, down = "Raise this branch's priority", "Lower this branch's priority"
    assert not _rowtool(edoc.ladder, up, 1).isEnabled()
    assert "already first" in _rowtool(edoc.ladder, up, 1).toolTip()
    assert not _rowtool(edoc.ladder, down, n).isEnabled()
    assert "already last" in _rowtool(edoc.ladder, down, n).toolTip()
    for i in range(2, n):                          # every arrow with somewhere to go stays live
        assert _rowtool(edoc.ladder, up, i).isEnabled() and _rowtool(edoc.ladder, down, i).isEnabled()
    assert _rowtool(edoc.ladder, down, 1).isEnabled() and _rowtool(edoc.ladder, up, n).isEnabled()


@pytest.mark.parametrize("bi,delta", [(0, -1), (5, +1)], ids=["top-up", "bottom-down"])
def test_an_end_move_is_no_edit_and_keeps_the_open_editor(edoc, bi, delta):
    """The arrow's own action, reached however: no write, no undo step, and the branch editor keeps its
    typing (it closed on every move, the no-op too)."""
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    before = repr(raw)
    edoc._edit_branch(3)
    edoc.editor.box.setPlainText("do = { hold_post = true }\n")
    edoc._move_row(bi, delta)
    assert repr(raw) == before and edoc._edits == []
    assert edoc.editor.unit == "watchman" and edoc.editor.bi == 3
    assert edoc.editor.box.toPlainText() == "do = { hold_post = true }\n"
    edoc._move_row(1, -1)                          # a real move still goes (and closes the editor)
    assert edoc._edits == [("BGLADE", "reorder watchman branches")]


def _shown_edit(edoc, app):
    edoc.resize(1100, 760)
    edoc.show()
    app.processEvents()
    edoc.edit_btn.setChecked(True)
    app.processEvents()


def test_esc_cancels_a_post_drag(edoc, app):
    """A REAL Esc key on the stage mid-drag: the post goes back, nothing is written, no undo step."""
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    _shown_edit(edoc, app)
    c = edoc.canvas
    i = next(k for k, r in enumerate(c._move_items) if r["handle"]["id"] == ("pos", "watchman"))
    home = c._move_items[i]["anchor"].pos()
    assert c._begin_drag(("handle", i))
    c._drag_world(900, 400)
    assert c._move_items[i]["anchor"].pos() != home
    c.setFocus()
    QTest.keyClick(c, Qt.Key.Key_Escape)
    assert c._drag is None and edoc._edits == [] and raw["npc"][0]["pos"] == [620, 170]
    assert not c._coords.isVisible()
    j = next(k for k, r in enumerate(c._move_items) if r["handle"]["id"] == ("pos", "watchman"))
    assert c._move_items[j]["anchor"].pos() == home, "the post stayed where the drag left it"
    # the drag's guide rings are the only untagged top-level ellipses (a marker dot carries its anchor's
    # tag in slot 2 -- read the slots, never parentItem(): the PySide ownership flip)
    assert c.guide_rings() == [] and not [
        it for it in c._scene.items() if isinstance(it, QGraphicsEllipseItem)
        and it.data(0) is None and it.data(2) is None], "a guide ring outlived the cancelled drag"
    c._end_drag()                                  # the release that follows the Esc writes nothing
    assert edoc._edits == []


def test_esc_cancels_a_ring_resize(edoc, app):
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    _shown_edit(edoc, app)
    c = edoc.canvas
    g = c._grip_items[0]
    _r, ui, bi, ci, verb = g["rid"]
    was = raw["behavior"]["unit"][ui]["branch"][bi]["when"][ci][verb][1]
    assert c._begin_drag(("grip", 0))
    c._drag_world(g["cx"] + 777, g["cz"])
    QTest.keyClick(c, Qt.Key.Key_Escape)
    assert c._drag is None and edoc._edits == []
    assert raw["behavior"]["unit"][ui]["branch"][bi]["when"][ci][verb][1] == was
    out = c._grip_items[0]["outline"].rect()
    assert abs(out.width() / 2 - was * 0.12) < 1e-6, "the ring kept the cancelled size"


def test_the_add_unit_dialog_is_deleted_after_it_answers(edoc, app):
    """B2: the prod picker (an instance QInputDialog parented to the doc) was never deleted -- one more
    dead dialog under the doc per Add unit. The modal is answered by a queued accept; nothing is shown
    to the developer beyond the offscreen platform."""
    import shiboken6
    edoc.show_field("BGLADE", demo_raw(), None)
    tries, seen = [], []

    def answer():
        tries.append(1)
        open_ = [w for w in QApplication.topLevelWidgets() if isinstance(w, QInputDialog) and w.isVisible()]
        if open_:
            seen.append(open_[0])                  # held, so its C++ life is read, not a wrapper's
            open_[0].accept()
        elif len(tries) < 200:                     # the modal is not up yet: look again shortly
            QTimer.singleShot(10, answer)
    QTimer.singleShot(0, answer)
    picked = edoc._ask_unit_dialog(["porter", "raider"])
    assert picked in ("porter", "raider") and len(seen) == 1, "the picker never came up"
    assert seen[0].parent() is edoc, "the picker is the doc's own child (the leak this fences)"
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    app.processEvents()
    assert not shiboken6.isValid(seen[0]), "the answered dialog is still alive under the doc"
    assert edoc.findChildren(QInputDialog) == []


# ================================================================== B3: squares, as the test is
def _ring_rect(edoc):
    rings = _scene_items(edoc.canvas, "ring")
    assert rings
    return rings


def test_near_rings_are_drawn_as_the_chebyshev_square_the_sim_tests(edoc):
    """B3: a point near the corner of a near ring is INSIDE by the compiler's |dx|<r AND |dz|<r (the sim
    agrees), and must be inside what the stage draws. A circle left it out by 41% of r."""
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)           # the watchman: near raider 450 / 300 / 900
    for it in _ring_rect(edoc):
        assert isinstance(it, QGraphicsRectItem), f"a ring is drawn as {type(it).__name__}"
    sim = behaviorsim.Sim(raw)
    me = sim._units[0]
    assert me.name == "watchman"
    for r in (450, 300, 900):
        corner = {"near": ["player", r]}
        ctx = {"player": (me.x + 0.95 * r, me.z + 0.95 * r)}
        assert sim._cond_eval(me, corner, ctx), "the sim's own test is the square"
        sx, sy = StageCanvas._pt(me.x + 0.95 * r, me.z + 0.95 * r)
        drawn = [it for it in _ring_rect(edoc) if abs(it.rect().width() / 2 - r * 0.12) < 1e-6]
        assert drawn and drawn[0].contains(QPointF(sx, sy)), f"the {r} ring leaves out a corner the test includes"


def test_a_corner_grip_drag_reads_the_chebyshev_radius(edoc, app):
    """The resize grip keeps working on the square: a diagonal drag sets r to the square's reach through
    the cursor (Euclidean read 566 for a 400 corner), and the outline follows."""
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    _shown_edit(edoc, app)
    g = edoc.canvas._grip_items[0]
    assert edoc.canvas._begin_drag(("grip", 0))
    edoc.canvas._drag_world(g["cx"] + 400, g["cz"] + 400)
    assert "radius 400u" in edoc.canvas._coords.text()
    assert abs(g["outline"].rect().width() - 2 * 400 * 0.12) < 1e-6
    edoc.canvas._end_drag()
    _r, ui, bi, ci, verb = g["rid"]
    assert raw["behavior"]["unit"][ui]["branch"][bi]["when"][ci][verb][1] == 400


# ================================================================== B4: the stage at the dial
def _knot_raw(n=12):
    npcs = [{"name": f"guard_{i}", "pos": [100 + 2 * i, 100 + 3 * i]} for i in range(n)]
    units = [{"npc": f"guard_{i}", "hp": 1, "branch": [{"do": {"hold_post": True}}]} for i in range(n)]
    return {"field": {"name": "KNOT"}, "player": {"spawn": [0, -1600]}, "npc": npcs,
            "marker": [{"name": "far", "pos": [2400, 1400]}],
            "behavior": {"unit": units}}


def _on_screen(c, it):
    return it.deviceTransform(c.viewportTransform()).mapRect(it.boundingRect())


@pytest.mark.parametrize("scale", [250, 300])
def test_clustered_labels_take_label_height_tiers_at_the_dial(app, scale):
    """B4: twelve posts in a knot at 250/300% -- every label on its own ground. The tier is read from each
    label's own font height (half of it, +1 px), the offset is the dial's (8 px at 100%), and the markers
    and handle squares grow with the dial too. (Offscreen metrics, self-consistent; the native child
    below measures real fonts.)"""
    d = BehaviorDoc(pick_palette("mist"), scale=scale)
    d.resize(1500, 1100)
    d.show()
    d.show_field("KNOT", _knot_raw(), None)
    d.edit_btn.setChecked(True)
    app.processEvents()
    c = d.canvas
    c.resetTransform()
    c._zoom = 1.0
    c._decollide_labels()
    k = scale / 100
    texts = [lab["item"] for lab in c._labels if lab["item"].text().startswith("guard_")]
    assert len(texts) == 12
    rects = [_on_screen(c, t) for t in texts]
    for a in range(len(rects)):
        for b in range(a + 1, len(rects)):
            assert not rects[a].intersects(rects[b]), \
                f"{texts[a].text()} overprints {texts[b].text()} at {scale}%"
    for lab in c._labels:                          # every candidate is home or whole tiers from it
        t, h = lab["item"], lab["item"].boundingRect().height()
        assert abs(lab["dx"]) == pytest.approx(8 * k) or lab["dx"] == pytest.approx(4 * k)
        off = (t.pos().y() - lab["dy"]) / ((h + 1) / 2)
        assert abs(off - round(off)) < 1e-6, f"{t.text()} sits {off:.2f} tiers from home"
    dots = [it for it in c._scene.items() if isinstance(it, QGraphicsEllipseItem) and it.data(2) == "post"]
    assert dots and all(it.rect().width() == pytest.approx(2 * 5 * k) for it in dots)
    grips = [it for it in c._scene.items() if isinstance(it, QGraphicsRectItem) and it.data(2) == "handle"]
    assert grips and all(it.rect().width() == pytest.approx(8 * k) for it in grips)
    d._sim_timer.stop()
    d.hide()


_NATIVE_LABELS_CHILD = r'''
import json, sys
from PySide6.QtCore import QRectF, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
sys.path.insert(0, "tests")
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan as BS
from ff9mapkit.workspace.behaviordoc import StageCanvas
from test_behaviordoc import demo_raw
pal = theme.pick_palette("mist")
knot = {"player": {"spawn": [0, -400]},
        "npc": [{"name": f"guard_{i}", "pos": [100 + 40 * i, 100 + 30 * (i % 3)]} for i in range(8)],
        "behavior": {"unit": [{"npc": f"guard_{i}", "hp": 1, "branch": [{"do": {"hold_post": True}}]}
                              for i in range(8)]}}
# a route along the field's bottom edge: its caption hangs BELOW the leg (dy > 0), so its home runs off
# the bottom of a short stage and only a tier up keeps it in view
edge = {"player": {"spawn": [0, 1500]}, "npc": [{"name": "sentry", "pos": [0, 3000]}],
        "behavior": {"unit": [{"npc": "sentry", "hp": 1, "branch": [
            {"do": {"patrol": [[0, 0], [0, 40], [40, 40]]}}]}]}}
bad = []
# the default window's stage at each rung (711x236 at 100%, 629x181 at 150%), a roomy one, and 250/300%
for name, raw in (("demo", demo_raw()), ("knot", knot), ("edge", edge)):
    for scale, w, h in ((100, 711, 236), (150, 629, 181), (150, 700, 400), (250, 900, 500), (300, 900, 500)):
        c = StageCanvas(pal, scale=scale)
        c.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        c.resize(w, h)
        c.show()
        app.processEvents()
        c.set_edit(True)
        c.set_model(BS.stage_model(raw), BS.cast_model(raw)["units"][0]["name"], refit=True,
                    handles=BS.stage_handles(raw))
        app.processEvents()
        c._fit()
        vw, vh = c.viewport().width(), c.viewport().height()
        rects = []
        for lab in c._labels:
            b = c.mapFromScene(lab["anchor"].pos())
            t = lab["item"]
            br = t.boundingRect()
            rects.append((t.text(), QRectF(b.x() + t.pos().x(), b.y() + t.pos().y(), br.width(), br.height())))
        dots = []
        for a, r in c._markers:
            p = c.mapFromScene(a.pos())
            dots.append(QRectF(p.x() - r, p.y() - r, 2 * r, 2 * r))
        at = f"{name} {scale}% {w}x{h}"
        for n, r in rects:
            if not (r.top() >= 0 and r.left() >= 0 and r.right() <= vw and r.bottom() <= vh):
                bad.append(f"{at}: {n!r} is cut by the stage edge")
            if any(r.adjusted(1, 1, -1, -1).intersects(d) for d in dots):
                bad.append(f"{at}: {n!r} is painted across a marker")
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                if rects[i][1].adjusted(1, 1, -1, -1).intersects(rects[j][1]):
                    bad.append(f"{at}: {rects[i][0]!r} overprints {rects[j][0]!r}")
        c.hide()
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "bad": bad}))
'''


def _native(code):
    import ff9mapkit
    pkg_root = Path(ff9mapkit.__file__).resolve().parent.parent
    env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                       timeout=300, env=env, cwd=str(pkg_root))
    lines = r.stdout.decode("utf-8", "replace").strip().splitlines()
    err = r.stderr.decode("utf-8", "replace")[-600:]
    if "QT-PLATFORM-UP" not in lines:
        pytest.skip(f"no native Qt platform here: {err}")
    assert r.returncode == 0, f"the measuring child crashed AFTER Qt came up:\n{err}"
    out = json.loads(lines[-1])
    if out["platform"] in ("offscreen", "minimal"):
        pytest.skip(f"no native font database ({out['platform']})")
    assert Path(out["file"]).resolve().is_relative_to(pkg_root)
    return out


def test_stage_labels_stay_clear_and_inside_the_stage_natively():
    """B4, measured with REAL fonts: the demo field, an eight-post knot and a route caption on the
    field's bottom edge, in the default window's stage at 100% and 150%, a roomy 150% stage, and
    250/300% -- no label across another or a marker dot, and none cut by the stage edge. Measured
    against this fence: the fixed 13 px tier overprinted three pairs at 300% and cut two labels at 150%;
    whole-label tiers pushed 'player spawn' off the short 150% stage; without the bottom edge in the
    on-screen test the edge route's caption hung below the stage."""
    out = _native(_NATIVE_LABELS_CHILD)
    assert out["bad"] == [], "\n".join(out["bad"])


# ================================================================== B5: the docked column yields
def test_the_instrument_buttons_elide_with_a_floor_at_the_dial(app):
    """B5's call sites: the lane buttons and a compiled flag row's Copy are ElideButtons, and their floor
    follows the dial (set again on a dial change)."""
    from ff9mapkit.workspace import widgets
    d = BehaviorDoc(pick_palette("mist"), scale=100)
    res = behaviorscan.CompileResult(ok=True)
    res.public_flags = [("a_long_public_flag_name_for_the_alarm", 8800)]
    d._set_result(res)
    copies = [b for b in d.flags_host.findChildren(QPushButton)]
    assert copies and all(isinstance(b, widgets.ElideButton) for b in copies)
    for b in (d.sweep_btn, d.compile_btn):
        assert isinstance(b, widgets.ElideButton)
        assert b.minimumWidth() == 72
    d.set_scale(150)
    assert d.sweep_btn.minimumWidth() == d.compile_btn.minimumWidth() == 108
    assert all(b.minimumWidth() == 72 for b in copies)
    d.hide()


_NATIVE_COLUMN_CHILD = r'''
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from ff9mapkit.editor import theme
from ff9mapkit.workspace import behaviorscan, style
from ff9mapkit.workspace.shell import _apply_app_theme
from ff9mapkit.workspace.behaviordoc import BehaviorDoc
pal = theme.pick_palette("mist")
_apply_app_theme(app, pal)
cut = []
W = 150                                      # under the 169 px Inspector of 1280 px at 150%
for scale in (100, 125, 150):
    d = BehaviorDoc(pal, scale=scale)
    res = behaviorscan.CompileResult(ok=True)
    res.public_flags = [("watchtower_alarm_raised", 8800), ("hire", 8801)]
    d._set_result(res)
    host = d.instruments
    host.setStyleSheet(style.qss(pal, "comfortable", scale))
    host.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    host.resize(W, 700)
    host.show()
    app.processEvents()
    if host.minimumSizeHint().width() > W:
        cut.append(f"{scale}%: the column asks {host.minimumSizeHint().width()} px")
    buttons = [d.sweep_btn, d.compile_btn] + d.flags_host.findChildren(type(d.sweep_btn))
    for b in buttons:
        right = b.mapTo(host, b.rect().topRight()).x()
        if right >= host.width():
            cut.append(f"{scale}%: {b.accessibleName()!r} ends at {right}")
        if b.isVisible() and b.text() == "":
            cut.append(f"{scale}%: a button lost its label")
    host.hide()
print(json.dumps({"platform": app.platformName(), "file": ff9mapkit.__file__, "cut": cut}))
'''


def test_the_docked_column_fits_a_narrow_inspector_natively():
    """B5, measured where widths are real: at 100/125/150% the column, a compiled flag row included,
    fits 150 px and no button runs past its edge (the Inspector has no sideways scroll)."""
    out = _native(_NATIVE_COLUMN_CHILD)
    assert out["cut"] == [], "\n".join(out["cut"])


# ================================================================== C1: Ctrl+Return applies
_CAST_TOML = """
[field]
id = 30996
name = "GROVE"
area = 11

[camera]
borrow = "c.bgx"

[player]
spawn = [0, 0]

[[npc]]
name = "Cid"
model = "GEO_SUB_F0_CID"
pos = [0, 400]

[[cutscene]]
actors = ["Cid"]
requires_scenario = 100
steps = [
  { say = "First line.", speaker = "Cid" },
  { animation = "idle", actor = "Cid" },
  { walk = [200, 400], actor = "Cid" },
  { animation = "walk" },
  { wait = 30 },
]

[[cutscene]]
requires_scenario = 300
steps = [ { say = "Dusk." } ]
"""


@pytest.fixture
def cdoc(app, tmp_path):
    d = CutsceneDoc(pick_palette("dark"))
    p = tmp_path / "GROVE.field.toml"
    p.write_text(_CAST_TOML, encoding="utf-8")
    d.show_field("GROVE", tomllib.loads(p.read_text(encoding="utf-8")), p)
    yield d
    d._restage_timer.stop()
    d.hide()
    d.instruments.setParent(None)


def _focused(app, doc, w):
    doc.resize(1100, 800)
    doc.show()
    doc.activateWindow()
    app.processEvents()
    w.setFocus()
    app.processEvents()
    assert doc.isActiveWindow() and w.hasFocus(), "the key would not reach the shortcut map"


def _ctrl_return(app, w, key=Qt.Key.Key_Return):
    QTest.keyClick(w, key, Qt.KeyboardModifier.ControlModifier)
    app.processEvents()


@pytest.mark.parametrize("key", [Qt.Key.Key_Return, Qt.Key.Key_Enter], ids=["return", "enter"])
def test_ctrl_return_applies_the_open_step(cdoc, app, key):
    cdoc._edit_step(0)
    box = cdoc.editor.value_text
    box.setPlainText("First line, rewritten.")
    _focused(app, cdoc, box)
    _ctrl_return(app, box, key)
    assert cdoc._raw["cutscene"][0]["steps"][0]["say"] == "First line, rewritten."
    assert box.toPlainText() == "First line, rewritten.", "the key typed a line break instead"
    assert not cdoc.has_unsaved(), "applied through the step's own Apply (it re-takes the typed state)"


def test_ctrl_return_takes_the_guarded_path_and_its_refusal(cdoc, app):
    """It clicks Apply, so a value Apply refuses is refused the same way: the editor says why, nothing is
    written. An ADD editor applies and advances a row, as its Apply does."""
    cdoc._edit_step(2)                             # the walk
    line = cdoc.editor.value_line
    cdoc.editor.x_speed.setText("fast")            # Apply refuses: "speed must be a whole number"
    _focused(app, cdoc, line)
    before = repr(cdoc._raw)
    _ctrl_return(app, line)
    assert repr(cdoc._raw) == before
    assert cdoc.editor.note.isVisibleTo(cdoc.editor) and cdoc.editor.note.text()
    cdoc._close_editor()
    cdoc._selected_step = None
    cdoc._add_step()
    cdoc.editor.value_text.setPlainText("A new last line.")
    _focused(app, cdoc, cdoc.editor.value_text)
    _ctrl_return(app, cdoc.editor.value_text)
    assert cdoc._raw["cutscene"][0]["steps"][-1].get("say") == "A new last line."
    assert cdoc.editor.insert_at == len(cdoc._raw["cutscene"][0]["steps"])


def test_ctrl_return_applies_the_scene_settings(cdoc, app):
    cdoc.rail.setCurrentRow(1)
    cdoc.settings_btn.setChecked(True)
    gate = cdoc._settings_getters["requires_scenario"].__self__
    gate.setText("444")
    assert cdoc.has_unsaved()
    _focused(app, cdoc, gate)
    _ctrl_return(app, gate)
    assert cdoc._raw["cutscene"][1]["requires_scenario"] == 444
    assert not cdoc.has_unsaved(), "applied through _apply_settings (it re-snapshots the card)"


def test_ctrl_return_outside_the_cards_does_nothing(cdoc, app):
    cdoc._edit_step(0)
    cdoc.editor.value_text.setPlainText("Typed, not applied.")
    _focused(app, cdoc, cdoc.rail)
    _ctrl_return(app, cdoc.rail)
    assert cdoc._raw["cutscene"][0]["steps"][0]["say"] == "First line."
    assert cdoc.has_unsaved()


# ================================================================== C2: names resolve once
@pytest.fixture
def resolver_calls(monkeypatch):
    from ff9mapkit import build
    calls = []
    real = build._resolve_actor_animation

    def counting(project, who, actor_npc, action):
        calls.append((who, action))
        return real(project, who, actor_npc, action)
    monkeypatch.setattr(build, "_resolve_actor_animation", counting)
    monkeypatch.setattr(cutscenescan, "_ANIM_IDS", {}, raising=False)
    return calls


def _board(raw):
    return cutscenescan.storyboard(raw, ".", None, 0)


def test_a_second_storyboard_resolves_no_name_again(resolver_calls):
    raw = tomllib.loads(_CAST_TOML)
    first = _board(raw)
    assert not first["error"] and len(resolver_calls) == 2, resolver_calls
    del resolver_calls[:]
    second = _board(raw)
    assert resolver_calls == [], f"the refresh resolved {resolver_calls} again"
    assert second == first


def test_a_model_change_resolves_again_and_matches_the_build(resolver_calls):
    """The key is the actor's own block: another model is another answer, never the cached one."""
    from ff9mapkit import build
    raw = tomllib.loads(_CAST_TOML)
    _board(raw)
    raw["npc"][0]["model"] = "GEO_NPC_F0_TMM"
    del resolver_calls[:]
    _board(raw)
    assert len(resolver_calls) == 2, "a model change was answered from the cache"
    project = build.FieldProject(raw, ".")
    steps = cutscenescan._cached_animation_ids(raw["cutscene"][0]["steps"], project, ["Cid"])
    for s, want in ((steps[1], "idle"), (steps[3], "walk")):
        assert s["animation"] == build._resolve_actor_animation(project, "Cid", raw["npc"][0], want)


def test_a_refused_name_says_the_builds_own_words_every_time(resolver_calls):
    raw = tomllib.loads(_CAST_TOML)
    raw["cutscene"][0]["steps"][1]["animation"] = "pirouette"
    first = _board(raw)
    assert "unknown animation 'pirouette'" in first["error"]
    del resolver_calls[:]
    second = _board(raw)
    assert second["error"] == first["error"] and resolver_calls == []


def test_the_board_refresh_call_site_spends_the_cache(cdoc, resolver_calls):
    """C2's call site: the doc's own storyboard refresh (the render's, then the warm re-judge's)."""
    cdoc.board_btn.setChecked(True)                # the first board resolves the two names
    assert len(resolver_calls) == 2, resolver_calls
    del resolver_calls[:]
    cdoc._refresh_board()
    cdoc._refresh_board()
    assert resolver_calls == [], f"each refresh resolved {resolver_calls} again"
    assert not (cdoc._board or {}).get("error")

"""Fences for the Behavior tab's ASYNC and REFEED lifecycles (:mod:`ff9mapkit.workspace.behaviordoc`).

Each test pins one GUI-audit row -- a result, a timer or an open editor outliving the document it
was made for:

- a dry-compile landing after a field switch (or onto a no-behavior field) is dropped, and the
  button never sticks on "Compiling…";
- the branch editor closes when its ``(unit, index)`` no longer names the branch it opened
  (a field switch, a close, ``＋ Branch`` then Ctrl+Z);
- a same-field refeed that CHANGED the document (an undo's new dict, a form edit in place) voids
  the sim and re-judges the armed sweep, as the doc's own edits do;
- a sweep verdict / retheme / dial change landing mid-drag no longer cancels the drag, and a
  redraw that does drop one gives the zoom hint back;
- the sim's Play stops on a hidden tab, and the timeline stops at a fixed horizon.

Offscreen Qt: no width is asserted (offscreen lies about width). No disk outside ``tmp_path``,
never the real install: the compile lane is fed fake results, the sweep reads the demo walkmesh
written under ``tmp_path``.
"""

from __future__ import annotations

import copy
import os

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtWidgets import QApplication                                      # noqa: E402

from ff9mapkit.editor.theme import pick_palette                                # noqa: E402
from ff9mapkit.workspace import behaviordoc, behaviorscan                      # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc, StageCanvas           # noqa: E402

from .test_behaviordoc import demo_raw, make_behavior_field                    # noqa: E402

BARE = {"field": {"name": "BARE", "id": 30992}, "player": {"spawn": [0, 0]}}   # no [behavior]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def doc(app):
    edits = []
    d = BehaviorDoc(pick_palette("mist"), on_edit=lambda m, lab: edits.append((m, lab)))
    d._edits = edits
    yield d
    d._resweep_timer.stop()
    d._sim_timer.stop()
    d.deleteLater()


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    qt_drain()


def _fake_result(tag):
    res = behaviorscan.CompileResult(ok=True)
    res.report = f"blackboard of {tag}"
    res.public_flags = [(f"{tag}_flag", 8800)]
    return res


class _HeldThread:
    """Stands in for ``threading.Thread``: records the worker call and never runs it, so the
    test lands the result itself, AFTER the switch -- the race, made deterministic."""
    held = []

    def __init__(self, target, args=(), daemon=None):
        _HeldThread.held.append((target, args))

    def start(self):
        pass


def _scene_tags(canvas):
    return [it.data(0) for it in canvas._scene.items() if it.data(0)]


# --------------------------------------------------------------------------- the compile lane
def test_a_compile_landing_after_a_field_switch_is_dropped(doc, tmp_path, monkeypatch):
    """Compile A, switch to B mid-run: A's report and flag Copy rows must not land on B, and the
    button must not stay "Compiling…" forever (the dropped run never comes back for it)."""
    monkeypatch.setattr(behaviordoc.threading, "Thread", _HeldThread)
    _HeldThread.held.clear()
    doc.show_field("A", demo_raw(), tmp_path / "a" / "field.toml")
    doc.compile_now()
    assert doc._busy and len(_HeldThread.held) == 1
    _target, (gen, path_a, _flags) = _HeldThread.held[0]
    doc.show_field("B", demo_raw(), tmp_path / "b" / "field.toml")
    assert not doc._busy and doc.compile_btn.isEnabled(), "the switch left the lane stuck busy"
    assert doc.compile_btn.text() == "Compile (dry)"
    doc._finish_compile((gen, path_a, _fake_result("A")))  # A's worker lands now
    assert not doc._has_result(), "A's report landed on B"
    assert not doc.report_box.isVisibleTo(doc.instruments)
    assert not doc.flags_host.findChildren(type(doc.compile_btn)), "A's flag Copy rows landed on B"
    doc.compile_now(sync=False)                            # B compiles normally afterwards
    _t2, (gen_b, path_b, _flags) = _HeldThread.held[1]
    doc._finish_compile((gen_b, path_b, _fake_result("B")))
    assert doc._has_result() and "B" in doc.report_box.toPlainText()


def test_a_no_behavior_field_and_a_close_drop_the_report_and_the_run(doc, tmp_path, monkeypatch):
    """The reset ran AFTER the no-behavior early return: a bare B kept A's report, and a run in
    flight still landed on it. Closing the project drops an in-flight run too."""
    monkeypatch.setattr(behaviorscan, "dry_compile", lambda path, flag_names=None: _fake_result("A"))
    doc.show_field("A", demo_raw(), tmp_path / "field.toml")
    doc.compile_now(sync=True)
    assert doc._has_result()
    doc.show_field("B", copy.deepcopy(BARE), tmp_path / "b.toml")
    assert not doc._has_result(), "a no-behavior field kept the previous field's report"
    assert not doc.report_box.isVisibleTo(doc.instruments)
    monkeypatch.setattr(behaviordoc.threading, "Thread", _HeldThread)
    _HeldThread.held.clear()
    doc.show_field("A", demo_raw(), tmp_path / "field.toml")
    doc.compile_now()
    _t, (gen, path_a, _flags) = _HeldThread.held[0]
    doc.show_none()
    assert not doc._busy and doc.compile_btn.isEnabled()
    doc._finish_compile((gen, path_a, _fake_result("A")))
    assert not doc._has_result(), "a closed project's compile landed"


# --------------------------------------------------------------------------- the branch editor
def _open_blank_branch(doc, raw):
    doc.show_field("BGLADE", raw, None)
    doc._ask_branch = lambda: ("blank", None)
    doc._add_branch()
    assert doc.editor.unit is not None and not doc.editor.isHidden()
    return doc.editor.unit, doc.editor.bi


def test_undo_of_an_added_branch_closes_its_editor_so_apply_cannot_hit_the_fallback(doc):
    raw = demo_raw()
    before = copy.deepcopy(raw)                            # the shell's undo snapshot
    unit, bi = _open_blank_branch(doc, raw)
    fallback = copy.deepcopy(behaviorscan._unit_row(before, unit)["branch"][bi])
    doc.show_field("BGLADE", copy.deepcopy(before), None)  # Ctrl+Z: the restored, NEW dict
    assert doc.editor.unit is None and doc.editor.isHidden(), \
        "the editor stayed bound to an index that is now the fallback"
    doc._apply_branch()                                    # Apply after the undo writes nothing
    assert behaviorscan._unit_row(doc._raw, unit)["branch"][bi] == fallback


def test_the_editor_closes_on_a_field_switch_and_on_close(doc):
    _open_blank_branch(doc, demo_raw())
    doc.show_field("OTHER", demo_raw(), None)
    assert doc.editor.unit is None and doc.editor.isHidden()
    _open_blank_branch(doc, demo_raw())
    doc.show_none()
    assert doc.editor.unit is None and doc.editor.isHidden()


def test_a_refeed_that_still_holds_the_branch_keeps_the_editor_and_its_text(doc):
    raw = demo_raw()
    unit, bi = _open_blank_branch(doc, raw)
    doc.editor.box.setPlainText(doc.editor.box.toPlainText() + "\n# typing")
    doc.show_field("BGLADE", raw, None)                    # a tab show: the same document
    assert doc.editor.unit == unit and doc.editor.bi == bi
    doc.show_field("BGLADE", copy.deepcopy(raw), None)     # a reload: new dict, same branch there
    assert doc.editor.unit == unit and "# typing" in doc.editor.box.toPlainText()


# --------------------------------------------------------------------------- refeed invalidation
def test_an_undo_refeed_voids_the_sim_and_rejudges_the_armed_sweep(doc, tmp_path):
    p = make_behavior_field(tmp_path)
    raw = demo_raw()
    doc.show_field("BGLADE", raw, p)
    doc.sweep_now(sync=True)
    assert doc._sweep_armed and _scene_tags(doc.canvas).count("jam")
    doc.sim_btn.setChecked(True)
    assert doc._sim is not None
    doc.show_field("BGLADE", raw, p)                       # an unchanged refeed (a tab show) ...
    assert doc.sim_btn.isChecked() and not doc._resweep_timer.isActive()   # ... voids nothing
    doc.show_field("BGLADE", copy.deepcopy(raw), p)        # Ctrl+Z: another document
    assert not doc.sim_btn.isChecked() and doc._sim is None, "the sim kept stepping the old tree"
    assert doc._resweep_timer.isActive(), "the sweep paint stayed on the old geometry"


def test_a_form_edit_in_place_is_a_change_too(doc, tmp_path):
    p = make_behavior_field(tmp_path)
    raw = demo_raw()
    doc.show_field("BGLADE", raw, p)
    doc.sweep_now(sync=True)
    doc.sim_btn.setChecked(True)
    raw["npc"][0]["pos"] = [600, 150]                      # the Editor form folds into the SAME dict
    doc.show_field("BGLADE", raw, p)
    assert not doc.sim_btn.isChecked() and doc._resweep_timer.isActive()


def test_the_docs_own_apply_keeps_its_editor_through_the_shell_refeed(doc):
    """The guard's false positive: an Apply edits the dict in place and the shell re-feeds it. That
    is the doc's OWN edit -- the editor stays on the branch it just wrote."""
    raw = demo_raw()
    doc.on_edit = lambda m, lab: doc.show_field("BGLADE", raw, None)   # the shell's re-feed
    unit, bi = _open_blank_branch(doc, raw)
    doc.editor.box.setPlainText('when = [{ hp_below = 3 }]\ndo = { hold_post = true }')
    doc._apply_branch()
    assert behaviorscan._unit_row(raw, unit)["branch"][bi]["when"] == [{"hp_below": 3}]
    assert doc.editor.unit == unit and doc.editor.bi == bi and not doc.editor.isHidden()
    doc.show_field("BGLADE", copy.deepcopy(raw), None)     # an undo of something ELSE: still there
    assert doc.editor.unit == unit


# --------------------------------------------------------------------------- the stage drag
def _edit_canvas(app, moves):
    raw = demo_raw()
    c = StageCanvas(pick_palette("mist"), on_move=lambda hid, x, z: moves.append((hid, x, z)))
    c.set_edit(True)
    c.set_model(behaviorscan.stage_model(raw), handles=behaviorscan.stage_handles(raw))
    assert c._move_items
    return c


def _jam_result():
    res = behaviorscan.SweepResult(ok=True)
    res.jams = [{"a": (0, 0), "b": (100, 0), "t0": 0.1, "t1": 0.4,
                 "mid": (20, 0), "span": 40.0, "name": "late"}]
    res.lines = [("error", "late jam")]
    return res


@pytest.mark.parametrize("landing", ["verdicts", "scale"])   # a retheme draws nothing itself: the host re-renders
def test_a_redraw_landing_mid_drag_keeps_the_drag(app, landing):
    moves = []
    c = _edit_canvas(app, moves)
    assert c._begin_drag(("handle", 0))
    anchor = c._drag["row"]["anchor"]
    c._drag_world(321, -123)
    if landing == "verdicts":
        c.set_verdicts(_jam_result())                      # the sweep worker lands 0.5 s in
    else:
        c.set_scale(125)
    assert c._drag is not None, f"a {landing} mid-drag cancelled the drag"
    assert anchor.scene() is c._scene                      # the grabbed item survived
    c._end_drag()
    assert moves and moves[-1][1:] == (321, -123), "the drop committed nothing"
    if landing == "verdicts":                              # the owed redraw paid at the drop
        assert "jam" in _scene_tags(c)
    c.deleteLater()


def test_a_drop_in_place_still_pays_the_owed_redraw(app):
    moves = []
    c = _edit_canvas(app, moves)
    c._begin_drag(("handle", 0))
    c.set_verdicts(_jam_result())
    assert "jam" not in _scene_tags(c)                     # deferred while the drag lives
    c._end_drag()                                          # no move -> no host re-render
    assert moves == [] and "jam" in _scene_tags(c)
    c.deleteLater()


def test_a_redraw_that_drops_a_drag_gives_the_hint_back(app):
    c = _edit_canvas(app, [])
    c._begin_drag(("handle", 0))
    c._hint_yielded = True                                 # the chip borrowed the hint's line
    c._hint.hide()
    raw = demo_raw()
    c.set_model(behaviorscan.stage_model(raw), handles=behaviorscan.stage_handles(raw))
    assert c._drag is None
    assert not c._hint.isHidden() and not c._hint_yielded, "the zoom hint stayed hidden"
    c.deleteLater()


# --------------------------------------------------------------------------- the sim timer
def test_play_pauses_when_the_tab_hides(doc):
    doc.show_field("BGLADE", demo_raw(), None)
    doc.show()
    doc.sim_btn.setChecked(True)
    doc.sim_play.setChecked(True)
    assert doc._sim_timer.isActive()
    doc.hide()                                             # another tab took the stage
    assert not doc._sim_timer.isActive(), "the stepper kept running on a hidden tab"
    assert not doc.sim_play.isChecked()                    # the button says paused, too


def test_the_timeline_stops_at_the_horizon(doc):
    doc.show_field("BGLADE", demo_raw(), None)
    doc.sim_btn.setChecked(True)
    doc.sim_play.setChecked(True)
    doc._sim_show(behaviordoc.SIM_HORIZON_TICKS + 900)
    assert doc._sim_pos == behaviordoc.SIM_HORIZON_TICKS
    assert doc._sim.head <= behaviordoc.SIM_HORIZON_TICKS, "the history grew past the horizon"
    assert doc.sim_slider.maximum() <= behaviordoc.SIM_HORIZON_TICKS
    assert not doc.sim_play.isChecked() and not doc._sim_timer.isActive()
    assert "horizon" in doc.sim_time.text()


# --------------------------------------------------------------------------- the review of batch 4
def test_a_compile_for_the_field_showing_again_still_lands(doc, tmp_path, monkeypatch):
    """Switch away and BACK mid-compile: the report is still this field's -- keep it."""
    monkeypatch.setattr(behaviordoc.threading, "Thread", _HeldThread)
    _HeldThread.held.clear()
    a = tmp_path / "a" / "field.toml"
    doc.show_field("A", demo_raw(), a)
    doc.compile_now()
    _t, (gen, path_a, _flags) = _HeldThread.held[0]
    doc.show_field("B", demo_raw(), tmp_path / "b" / "field.toml")
    doc.show_field("A", demo_raw(), a)
    doc._finish_compile((gen, path_a, _fake_result("A")))
    assert doc._has_result() and "A" in doc.report_box.toPlainText()


def test_the_sim_horizon_covers_the_fields_own_countdown():
    tps = behaviordoc.behaviorsim.TICKS_PER_SEC
    assert behaviordoc.sim_horizon({}) == behaviordoc.SIM_HORIZON_TICKS
    assert behaviordoc.sim_horizon({"siege": {"timer": 600}}) == 630 * tps, "a 10-minute siege's end was cut"
    assert behaviordoc.sim_horizon({"behavior": {"timer": 30000}}) == behaviordoc.SIM_HORIZON_CAP
    assert behaviordoc.sim_horizon({"behavior": {"timer": 60}}) == behaviordoc.SIM_HORIZON_TICKS


def test_a_stage_drag_on_the_open_branch_does_not_close_it_later(doc):
    """The doc's OWN drag changed the branch; the next outside refeed read that as a change made under
    the editor and threw the typed text away."""
    raw = demo_raw()
    doc.on_edit = lambda m, lab: doc.show_field("BGLADE", raw, None)   # the shell's refeed
    doc.show_field("BGLADE", raw, None)
    doc._selected_unit = "watchman"
    doc._edit_branch(2)
    doc.editor.box.setPlainText(doc.editor.box.toPlainText() + chr(10) + "# typing")
    doc._on_stage_radius(("radius", 0, 2, 1, "near"), 600)
    assert doc.editor.unit == "watchman"
    raw["field"]["id"] = 30993                             # an unrelated outside edit, in place
    doc.show_field("BGLADE", raw, None)
    assert doc.editor.unit == "watchman" and "# typing" in doc.editor.box.toPlainText()


def test_a_stamp_above_the_open_fallback_does_not_get_overwritten(doc):
    raw = demo_raw()
    doc.show_field("BGLADE", raw, None)
    unit = doc._selected_unit
    n = len(behaviorscan._unit_row(raw, unit)["branch"])
    doc._edit_branch(n - 1)                                # the FALLBACK is open
    doc._ask_branch = lambda: ("alarm_once", None)
    doc._add_branch()                                      # the stamp lands at n-1
    doc.show_field("BGLADE", raw, None)
    stamped = copy.deepcopy(behaviorscan._unit_row(raw, unit)["branch"][n - 1])
    doc._apply_branch()
    branches = behaviorscan._unit_row(raw, unit)["branch"]
    assert branches[n - 1] == stamped, "Apply overwrote the stamped row with the fallback"
    assert doc.editor.bi == n

"""Fences for the Behavior tab's audit batch b5 (behaviordoc / behaviorsim / behaviorscan).

Each fence pins one reported defect, offscreen, on the synthetic demo field that
``test_behaviordoc`` owns (kit-authored, zero Square-Enix bytes). Nothing here reads the real
install or writes outside ``tmp_path``; widths are never asserted (offscreen lies about width).

  * an empty route (``patrol = []``) validated clean, crashed the stage mid-draw, and the crash
    skipped ``on_edit`` -- a changed document with no dirty dot and no undo step;
  * Compile and Sweep never passed the open campaign's flag names, so a campaign member gating on
    a campaign-owned flag failed as "unknown flag name";
  * the sim raised on a doc that validates clean (``near = ["player"]``): Simulate froze, Play
    threw ~30x a second, silently;
  * ``branch_toml`` emitted a raw newline inside a TOML basic string, so a multi-line announce
    opened in the branch editor as text its own parser refused;
  * the compile note never said the report was stale after a later edit or a save.
"""

from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6", reason="GUI extra not installed")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")

from PySide6.QtWidgets import QApplication                                     # noqa: E402

from ff9mapkit.editor.theme import pick_palette                                # noqa: E402
from ff9mapkit.workspace import behaviorscan, behaviorsim                      # noqa: E402
from ff9mapkit.workspace.behaviordoc import BehaviorDoc, StageCanvas           # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from test_behaviordoc import FIELD_TOML, demo_raw, make_behavior_field         # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def edoc(app):
    """An editable doc + its on_edit spy (the shell seam): [(member, label), ...]."""
    edits = []
    d = BehaviorDoc(pick_palette("mist"), on_edit=lambda m, lab: edits.append((m, lab)))
    d._edits = edits
    yield d
    d.deleteLater()


def _scene_tags(doc):
    return [it.data(0) for it in doc.canvas._scene.items() if it.data(0)]


# --------------------------------------------------------------------------- row 1: empty route
def test_an_empty_patrol_applies_draws_and_is_named_a_problem(edoc):
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    edoc._edit_branch(5)                           # the watchman's patrol-the-ring fallback
    edoc.editor.box.setPlainText("do = { patrol = [] }\n")
    _branch, note, state = edoc._check_branch(edoc.editor.box.toPlainText())
    assert state == "warn" and "at least 2" in note   # the live check says so before Apply
    edoc._apply_branch()                           # used to raise IndexError out of _draw
    assert raw["behavior"]["unit"][0]["branch"][5]["do"] == {"patrol": []}
    assert edoc._edits == [("BGLADE", "edit watchman branch 6")]   # dirty dot + undo step
    assert "at least 2" in edoc.problems_lbl.text()
    assert "post" in _scene_tags(edoc)            # the stage drew to completion
    edoc.edit_btn.setChecked(True)                 # the handle layer redraws the same model


def test_the_edit_step_survives_a_render_that_raises(edoc, monkeypatch):
    """The mutation has landed before the render; on_edit must run even if the render dies."""
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, None)
    edoc._edit_branch(4)
    edoc.editor.box.setPlainText('do = { chase = "raider", standoff = 200, speed = 65 }\n')

    def boom(**_k):
        raise RuntimeError("render died")
    monkeypatch.setattr(edoc, "_render", boom)
    with pytest.raises(RuntimeError):
        edoc._apply_branch()
    assert edoc._edits == [("BGLADE", "edit watchman branch 5")]


def test_short_routes_are_validated_and_skipped_by_the_stage():
    raw = demo_raw()
    branches = raw["behavior"]["unit"][0]["branch"]
    branches[5]["do"] = {"patrol": []}
    branches[1]["do"] = {"flee": "raider", "to": ["market"], "speed": 75}
    probs = behaviorscan.validate_problems(raw)
    assert any("patrol has 0 waypoints" in p for p in probs), probs
    assert any("flee has 1 refuge" in p for p in probs), probs
    m = behaviorscan.stage_model(raw)
    assert all(r["points"] for r in m["routes"])              # an EMPTY route draws nothing...
    assert [len(r["points"]) for r in m["refuges"]] == [1]    # ...a refuge flag does
    assert not behaviorscan.validate_problems(demo_raw())   # the valid demo stays clean


# --------------------------------------------------------------------------- row 2: campaign flags
# a bystander (no behavior unit -- a behavior npc may not reveal-gate) appears on a campaign flag
_GATED = FIELD_TOML.replace("\n[behavior]\n", '\n[[npc]]\nname = "bystander"\npos = [200, 300]\n'
                            'requires_flag = "chapel_open"\n\n[behavior]\n', 1)
_NAMES = {"chapel_open": 8720}


def _gated_field(root: Path) -> Path:
    p = make_behavior_field(root)
    assert _GATED != FIELD_TOML                    # the fixture really gates on a campaign name
    p.write_text(_GATED, encoding="utf-8")
    return p


def test_dry_compile_takes_the_campaign_flag_names(tmp_path):
    p = _gated_field(tmp_path)
    bare = behaviorscan.dry_compile(p)
    assert not bare.ok and any("unknown flag name" in x for x in bare.problems)
    res = behaviorscan.dry_compile(p, _NAMES)
    assert res.ok, res.problems


def test_compile_and_sweep_spend_the_flag_names_seam(app, tmp_path):
    p = _gated_field(tmp_path)
    calls = []

    def names():
        calls.append(1)
        return dict(_NAMES)
    d = BehaviorDoc(pick_palette("mist"), flag_names_fn=names)
    try:
        d.show_field("BGLADE", demo_raw(), p)
        d.compile_now(sync=True)
        assert d._result is not None and d._result.ok, d._result.problems
        d.sweep_now(sync=True)
        assert d._wmesh is not None, d.sweep_note.text()   # not "no walkmesh resolved"
        assert len(calls) == 2
    finally:
        d.deleteLater()


def test_the_shell_wires_the_campaign_flag_names_into_the_behavior_doc():
    src = (Path(__file__).resolve().parents[1] / "ff9mapkit" / "workspace" / "shell.py") \
        .read_text(encoding="utf-8")
    at = src.index("self.behavior_doc = BehaviorDoc(")
    ctor = src[at:src.index(")", src.index("on_edit=self._on_behavior_edit", at)) + 1]
    assert "flag_names_fn=self._campaign_flag_names" in ctor


# --------------------------------------------------------------------------- row 3: sim leniency
def _bad_near_raw():
    raw = demo_raw()
    raw["behavior"]["unit"][0]["branch"][4]["when"] = [{"near": ["player"]}]
    return raw


def test_a_malformed_condition_reads_false_with_a_note_not_a_raise():
    raw = _bad_near_raw()
    assert not behaviorscan.validate_problems(raw)  # the trigger validates clean
    sim = behaviorsim.Sim(raw)
    st = sim.at(30)                                # used to raise IndexError on tick 1
    assert st is not None and sim.head >= 30
    assert any("could not be read" in n for n in sim.notes)


def test_simulate_survives_a_stepper_that_raises(edoc, monkeypatch):
    edoc.show_field("BGLADE", demo_raw(), None)
    edoc.sim_btn.setChecked(True)
    assert edoc._sim is not None

    def boom(_tick):
        raise ValueError("bad row")
    monkeypatch.setattr(edoc._sim, "at", boom)
    edoc.sim_play.setChecked(True)
    edoc._sim_show(5)                              # Play's timer slot: must not raise
    assert not edoc.sim_play.isChecked() and not edoc._sim_timer.isActive()
    assert "sim stopped" in edoc.sim_event.fullText()
    edoc.sim_btn.setChecked(False)


def test_simulate_that_cannot_start_says_why(edoc, monkeypatch):
    edoc.show_field("BGLADE", demo_raw(), None)

    def boom(_src):
        raise TypeError("unbuildable")
    monkeypatch.setattr(behaviorsim, "Sim", boom)
    edoc.sim_btn.setChecked(True)                  # used to raise out of the toggled slot
    assert not edoc.sim_btn.isChecked() and edoc._sim is None
    assert "Simulate could not start" in edoc.problems_lbl.text()


# --------------------------------------------------------------------------- row 4: TOML escapes
@pytest.mark.parametrize("text", ["a\nb", "tab\there", "ctl\x01\x7f", 'q"uote\\slash',
                                  "cr\r\nlf", "café — ok"])
def test_branch_toml_round_trips_control_characters(text):
    br = {"when": [{"flag": "alarm"}], "do": {"announce": text}, "once": "cry"}
    parsed, err = behaviorscan.parse_branch(behaviorscan.branch_toml(br))
    assert err is None, err
    assert parsed == br


def test_a_multi_line_announce_opens_editable_and_applies(edoc):
    raw = demo_raw()
    raw["behavior"]["unit"][0]["branch"][2]["do"] = {"announce": "Raiders!\nTo the gate!"}
    edoc.show_field("BGLADE", raw, None)
    edoc._edit_branch(2)
    _b, note, state = edoc._check_branch(edoc.editor.box.toPlainText())
    assert state != "error", note
    edoc._apply_branch()
    assert raw["behavior"]["unit"][0]["branch"][2]["do"] == {"announce": "Raiders!\nTo the gate!"}
    assert edoc._edits == [("BGLADE", "edit watchman branch 3")]


# --------------------------------------------------------------------------- row 5: stale report
def test_the_compile_note_goes_stale_after_an_edit(edoc, tmp_path):
    p = make_behavior_field(tmp_path)
    raw = demo_raw()
    edoc.show_field("BGLADE", raw, p)
    edoc.compile_now(sync=True)
    assert "Compiles" in edoc.compile_note.text() and "STALE" not in edoc.compile_note.text()
    edoc.show_field("BGLADE", raw, p)              # a plain re-feed is not a change
    assert "STALE" not in edoc.compile_note.text()
    edoc._edit_branch(4)
    edoc.editor.box.setPlainText('do = { chase = "raider", standoff = 200, speed = 65 }\n')
    edoc._apply_branch()
    assert "STALE" in edoc.compile_note.text()
    assert edoc.compile_note.property("state") == "warn"
    edoc.show_field("BGLADE", raw, p, dirty=True)  # the shell's re-feed keeps it stale
    assert "STALE" in edoc.compile_note.text()
    edoc.compile_now(sync=True)                    # a fresh compile clears it
    assert "STALE" not in edoc.compile_note.text()


def test_the_compile_note_goes_stale_after_a_save_or_an_outside_edit(edoc, tmp_path):
    p = make_behavior_field(tmp_path)
    raw = demo_raw()
    raw["behavior"]["unit"][1]["hp"] = 7           # an unsaved edit the compile cannot read
    edoc.show_field("BGLADE", raw, p, dirty=True)
    edoc.compile_now(sync=True)                    # read the SAVED file, not these edits
    assert "SAVED file" in edoc.compile_note.text() and "STALE" not in edoc.compile_note.text()
    edoc.show_field("BGLADE", raw, p, dirty=False)  # ...and then a save landed them
    assert "STALE" in edoc.compile_note.text()

    edoc.compile_now(sync=True)
    assert "STALE" not in edoc.compile_note.text()
    raw["behavior"]["unit"][1]["hp"] = 9           # the Editor form / an undo, not _after_edit
    edoc.show_field("BGLADE", raw, p, dirty=True)
    assert "STALE" in edoc.compile_note.text()


def test_a_compile_landing_after_a_switch_back_keeps_the_basis_of_its_press(app, tmp_path,
                                                                            monkeypatch):
    """The stale note meets the compile generation guard: a compile pressed on A, landing after a
    switch to B and BACK, is still A's report -- and is judged against A as it was AT THE PRESS
    (not as it is when the worker lands), so a change made in between reads STALE. The worker
    also carries the campaign's flag names."""
    from ff9mapkit.workspace import behaviordoc

    held = []

    class _Held:
        def __init__(self, target, args=(), daemon=None):
            held.append(args)

        def start(self):
            pass

    monkeypatch.setattr(behaviordoc.threading, "Thread", _Held)
    names = {"camp_gate": 8800}
    d = BehaviorDoc(pick_palette("mist"), flag_names_fn=lambda: names)
    try:
        a = tmp_path / "a" / "field.toml"
        d.show_field("A", demo_raw(), a)
        d.compile_now()
        gen, path_a, flags = held[0]
        assert flags == names, "the worker must receive the open campaign's flag names"
        d.show_field("B", demo_raw(), tmp_path / "b" / "field.toml")
        moved = demo_raw()
        moved["behavior"]["unit"][1]["hp"] = 9     # A came back changed (an undo, a form edit)
        d.show_field("A", moved, a)
        d._finish_compile((gen, path_a, behaviorscan.CompileResult(ok=True)))
        assert d._has_result(), "a switch away and back keeps this field's report"
        assert "STALE" in d.compile_note.text()
    finally:
        d._resweep_timer.stop()
        d._sim_timer.stop()
        d.deleteLater()



# --------------------------------------------------------------------------- the review of batch 5
def test_a_one_point_route_still_draws_as_its_marker(app):
    """Hiding a 1-point patrol hid the author's half-made route; only an EMPTY one draws nothing."""
    raw = demo_raw()
    raw["behavior"]["unit"][0]["branch"][5]["do"] = {"patrol": ["market"]}
    m = behaviorscan.stage_model(raw)
    assert any(r["verb"] == "patrol" and len(r["points"]) == 1 for r in m["routes"])
    c = StageCanvas(pick_palette("mist"))
    c.set_model(m)                                 # must not raise on a one-point route
    c.deleteLater()


def test_an_undo_back_to_the_saved_state_is_not_stale(edoc, tmp_path):
    """A dirty compile reads the SAVED file; undoing back to it makes the report current again."""
    from ff9mapkit.editor.model import FieldDoc
    p = make_behavior_field(tmp_path)
    saved = FieldDoc.load(p).data
    raw = copy.deepcopy(saved)
    raw["behavior"]["unit"][1]["hp"] = 7
    edoc.show_field("BGLADE", raw, p, dirty=True)
    edoc.compile_now(sync=True)
    edoc.show_field("BGLADE", copy.deepcopy(saved), p, dirty=False)   # undone back to the saved file
    assert "STALE" not in edoc.compile_note.text(), edoc.compile_note.text()
    assert "SAVED file" not in edoc.compile_note.text(), "nothing unsaved is left to exclude"


def test_unreadable_conditions_are_said_on_the_face(edoc):
    raw = demo_raw()
    raw["behavior"]["unit"][0]["branch"][0]["when"] = [{"near": ["player"]}]
    edoc.show_field("BGLADE", raw, None)
    edoc.sim_btn.setChecked(True)
    edoc._sim_show(60)
    assert "could not be read" in edoc.sim_note.text(), edoc.sim_note.text()
    assert edoc.sim_note.property("state") == "warn"

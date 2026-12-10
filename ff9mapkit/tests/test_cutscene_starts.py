"""Fences for how a scene starts, on the Cutscene tab: Scene settings has "Starts" (when the room loads,
or a wait for a talk, a walk-in zone or a press zone) where a trigger could only be typed in the file;
the scene list's second line says what a waiting scene waits for (it said "any time"); the stage draws
the zone, its corners drag, and rings the NPC a talk to whom starts it; and Duplicate tells the truth
about a waiting scene's copy (no clash: the first one waiting starts first).

Behaviour and words only, so offscreen is sound.
"""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication                   # noqa: E402

from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenescan as cs           # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc      # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _fed, _shown  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def doc(app):
    d = CutsceneDoc(pick_palette("dark"), on_edit=lambda *_a: None)
    yield d
    d.hide()
    d.instruments.setParent(None)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    yield
    for w in QApplication.topLevelWidgets():
        for t in ("_restage_timer", "_rail_timer", "_balance_timer"):
            try:
                tm = getattr(w, t, None)
                if tm is not None:
                    tm.stop()
            except RuntimeError:
                pass
    qt_drain()


def _settle():
    QApplication.processEvents()
    QApplication.processEvents()


def _open_settings(doc):
    doc.rail.setCurrentRow(0)
    doc.settings_btn.setChecked(True)
    _settle()


def _start(doc, kind, npc=None, bubble=None):
    doc.start_kind.setCurrentIndex(doc.start_kind.findData(kind))
    if npc is not None:
        doc.start_npc.setCurrentIndex(doc.start_npc.findText(npc))
    if bubble is not None:
        doc.start_bubble.setChecked(bubble)


def _scene0(doc):
    return cs._block(doc._raw, 0)


# ============================================================================================
# the model
# ============================================================================================
def test_start_state_and_words_read_every_trigger():
    z = [[0, 0], [100, 0], [100, -100], [0, -100]]
    assert cs.start_state({}) == ("load", "", False) and cs.start_words({}) == ""
    assert cs.start_state({"trigger": {"npc": "Hilde"}}) == ("talk", "Hilde", False)
    assert cs.start_words({"trigger": {"npc": "player"}}) == "talk to the player"
    assert cs.start_state({"trigger": {"zone": z}}) == ("walk", "", False)
    assert cs.start_state({"trigger": {"zone": z, "on": "press", "bubble": True}}) == ("press", "", True)
    assert [cs.start_words({"trigger": t}) for t in ({"zone": z}, {"zone": z, "on": "press"})] == \
        ["walk-in zone", "press zone"]


def test_set_scene_start_writes_the_builds_shapes_and_keeps_a_zones_corners():
    raw = {"marker": [{"name": "a", "pos": [100, 300]}, {"name": "b", "pos": [300, 500]}],
           "cutscene": [{"actors": ["player"], "steps": [{"say": "x"}]}]}
    cs.set_scene_start(raw, 0, "walk")
    zone = raw["cutscene"][0]["trigger"]["zone"]
    assert zone == [[50, 550], [350, 550], [350, 250], [50, 250]], "a square round the room's middle"
    cs.set_zone_point(raw, 0, 1, 410.6, 600.2)
    cs.set_scene_start(raw, 0, "press", bubble=True)
    assert raw["cutscene"][0]["trigger"] == {"zone": [[50, 550], [411, 600], [350, 250], [50, 250]],
                                             "on": "press", "bubble": True}, "the corners stay"
    cs.set_scene_start(raw, 0, "walk", bubble=True)
    assert "bubble" not in raw["cutscene"][0]["trigger"], "the '!' rides a press zone only"
    cs.set_scene_start(raw, 0, "talk", npc="Hilde")
    assert raw["cutscene"][0]["trigger"] == {"npc": "Hilde"}
    cs.set_scene_start(raw, 0, "load")
    assert "trigger" not in raw["cutscene"][0]
    with pytest.raises(ValueError):
        cs.set_scene_start(raw, 0, "sometimes")


def test_a_new_zone_is_never_under_the_players_start():
    raw = {"player": {"spawn": [-200, 500]}, "cutscene": [{"steps": []}]}
    zone = cs.default_zone(raw)
    xs, zs = [p[0] for p in zone], [p[1] for p in zone]
    assert not (min(xs) <= -200 <= max(xs) and min(zs) <= 500 <= max(zs)), zone
    assert cs.default_zone({}) == [[-150, 150], [150, 150], [150, -150], [-150, -150]]


def test_the_note_says_the_builds_refusals_plainly():
    raw = {"cutscene": [{"steps": [{"say": "x"}]}]}
    words, state = cs.start_note(raw, 0, "talk", "Hilde")
    assert state == "warn" and "needs someone in it" in words
    raw["cutscene"][0]["actors"] = ["player"]
    raw["cutscene"] += [{"actors": ["player"], "trigger": {"npc": "x"}, "steps": []} for _ in range(8)]
    words, state = cs.start_note(raw, 0, "walk")
    assert state == "warn" and "at most 8" in words
    assert cs.start_note(raw, 0, "load") == ("", "")


# ============================================================================================
# Scene settings: Starts
# ============================================================================================
def test_a_talk_start_is_set_in_settings_and_said_everywhere(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    assert doc.start_kind.currentData() == "load" and doc.start_npc.isHidden()
    _start(doc, "talk", npc="Tam")
    assert not doc.start_npc.isHidden() and "Tam says their own line" in doc.start_note.text()
    assert not doc.settings_unapplied.isHidden(), "a change of how it starts is a change"
    doc._apply_settings()
    assert _scene0(doc)["trigger"] == {"npc": "Tam"}
    assert doc.scene_gate.fullText().startswith("plays when you talk to Tam")
    assert doc.rail.item(0).text().split("\n")[1] == "talk to Tam · 3 steps"
    assert doc.settings_unapplied.isHidden()


def test_the_talk_list_is_the_rooms_npcs_and_a_talk_to_nobody_is_refused(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    _start(doc, "talk")
    assert [doc.start_npc.itemText(i) for i in range(doc.start_npc.count())] == ["Cid", "Mira", "Tam"]
    doc.start_npc.setCurrentIndex(-1)
    doc._apply_settings()
    assert "trigger" not in _scene0(doc) and doc.settings_note.property("state") == "error"


def test_a_hand_typed_talk_to_an_unknown_name_is_shown_not_changed(doc, tmp_path):
    toml = FIELD_TOML.replace("requires_scenario = 100\n", 'requires_scenario = 100\ntrigger = { npc = "Hld" }\n', 1)
    assert toml != FIELD_TOML
    _shown(doc, tmp_path, toml=toml)
    _open_settings(doc)
    assert doc.start_npc.currentText() == "Hld" and doc.settings_unapplied.isHidden()


def test_a_zone_start_draws_its_zone_and_the_corners_drag(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    _start(doc, "walk")
    doc._apply_settings()
    _settle()
    trig = _scene0(doc)["trigger"]
    assert set(trig) == {"zone"} and len(trig["zone"]) == 4
    assert doc.rail.item(0).text().split("\n")[1] == "walk-in zone · 3 steps"
    assert doc._stage_open, "the zone is drawn on the stage, to drag"
    assert "trigger" in doc.canvas.drawn_tags
    assert "starts the scene" in [w for _s, _t, w in doc.stage_key._items]
    ids = [h["id"] for h in doc._stage_handles()]
    assert ids == [("zone_pt", 0, j) for j in range(4)]
    name_box = doc._settings_getters["name"].__self__
    name_box.setText("At the gate")                    # typed, not applied
    doc._on_stage_move(("zone_pt", 0, 2), 777.4, -55.6)
    _settle()
    assert _scene0(doc)["trigger"]["zone"][2] == [777, -56]
    assert name_box.text() == "At the gate", "a corner's drag rebuilt the card over the typing"


def test_a_selected_walk_drags_its_target_not_the_zone(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    _start(doc, "walk")
    doc._apply_settings()
    doc.settings_btn.setChecked(False)
    doc._on_step_select(0)                             # Cid walks to the altar
    assert [h["id"][0] for h in doc._stage_handles()] == ["target"]


def test_a_press_zone_keeps_its_corners_and_its_bubble(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    _start(doc, "walk")
    doc._apply_settings()
    corners = [list(p) for p in _scene0(doc)["trigger"]["zone"]]
    _start(doc, "press", bubble=True)
    assert not doc.start_bubble.isHidden() and "presses the action button" in doc.start_note.text()
    doc._apply_settings()
    assert _scene0(doc)["trigger"] == {"zone": corners, "on": "press", "bubble": True}
    assert doc.rail.item(0).text().split("\n")[1] == "press zone · 3 steps"
    _start(doc, "load")
    doc._apply_settings()
    assert "trigger" not in _scene0(doc)
    assert "trigger" not in doc.canvas.drawn_tags


def test_a_narration_scene_is_told_it_needs_someone(doc, tmp_path):
    _shown(doc, tmp_path)
    doc.rail.setCurrentRow(1)                          # scene #1: narration
    doc.settings_btn.setChecked(True)
    _settle()
    _start(doc, "walk")
    assert doc.start_note.property("state") == "warn" and "needs someone in it" in doc.start_note.text()


def test_close_drops_a_changed_start(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    _start(doc, "walk")
    doc.settings_btn.setChecked(False)
    assert "trigger" not in _scene0(doc)


def test_the_talk_npc_is_ringed_on_the_stage(doc, tmp_path):
    toml = FIELD_TOML.replace("requires_scenario = 100\n", 'requires_scenario = 100\ntrigger = { npc = "Tam" }\n', 1)
    _shown(doc, tmp_path, toml=toml)
    doc.pin_stage(True)
    _settle()
    rings = [it for it in doc.canvas._scene.items() if it.data(0) == "trigger"]
    assert rings and "Talking to Tam starts this scene" in rings[0].toolTip()
    assert doc._zone_handles() is None, "a talk has no zone to drag"


# ============================================================================================
# the clash, and Duplicate
# ============================================================================================
def test_a_waiting_scene_at_an_entry_scenes_beat_is_no_problem(doc, tmp_path):
    toml = (FIELD_TOML.replace("requires_scenario = 300\n", "requires_scenario = 100\n", 1))
    _fed(doc, tmp_path, toml)
    assert [r for r in doc._problems if r["short"] == "plays with another scene"], "premise: a clash"
    doc.rail.setCurrentRow(1)
    cs.set_scene_start(doc._raw, 1, "talk", npc="Tam")
    doc._render()
    assert not [r for r in doc._problems if r["short"] == "plays with another scene"]


def test_duplicating_a_waiting_scene_says_the_first_one_starts_first(doc, tmp_path):
    toml = FIELD_TOML.replace("requires_scenario = 100\n", 'requires_scenario = 100\ntrigger = { npc = "Tam" }\n', 1)
    _shown(doc, tmp_path, toml=toml)
    doc.rail.setCurrentRow(0)
    doc._dup_scene()
    _settle()
    words = doc.settings_note.text()
    assert "waits for the same thing as scene #0 (talk to Tam)" in words, words
    assert doc.settings_note.property("state") != "warn", "no clash to warn of"


# ============================================================================================
# what each fence above could not see (the deliberate-break run's six misses)
# ============================================================================================
_ZONED = FIELD_TOML.replace(
    "requires_scenario = 100\n",
    "requires_scenario = 100\ntrigger = { zone = [[5000, 5000], [5300, 5000], [5300, 4700], [5000, 4700]] }\n", 1)


def test_the_starts_row_shows_only_what_its_choice_needs(doc, tmp_path):
    _shown(doc, tmp_path)
    _open_settings(doc)
    assert doc.start_npc.isHidden() and doc.start_bubble.isHidden() and doc.start_note.isHidden()
    _start(doc, "talk", npc="Tam")
    assert not doc.start_npc.isHidden() and doc.start_bubble.isHidden() and not doc.start_note.isHidden()
    _start(doc, "walk")
    assert doc.start_npc.isHidden() and doc.start_bubble.isHidden() and not doc.start_note.isHidden()
    _start(doc, "press")
    assert doc.start_npc.isHidden() and not doc.start_bubble.isHidden()


def test_the_stage_opens_for_a_zone_while_settings_is_open(doc, tmp_path):
    assert _ZONED != FIELD_TOML
    _shown(doc, tmp_path, toml=_ZONED, stage=False)
    doc.rail.setCurrentRow(0)
    _settle()
    assert not doc._stage_open, "premise: nothing asks for the stage"
    doc.settings_btn.setChecked(True)
    _settle()
    assert doc._stage_open


def test_a_zone_far_from_everything_is_on_the_stage(doc, tmp_path):
    _shown(doc, tmp_path, toml=_ZONED)
    _settle()
    from PySide6.QtCore import QPointF
    c = doc.canvas
    room = c._drawn_rect
    for x, z in ((5000, 5000), (5300, 4700)):
        assert room.contains(QPointF(*c._pt(x, z))), f"corner {(x, z)} is off the stage {room}"


def test_a_read_only_fields_zone_does_not_drag(doc, tmp_path):
    import tomllib
    doc.show_field("GLEN", tomllib.loads(_ZONED), tmp_path / "GLEN.field.toml",
                   readonly_reason="that is a bundled example")
    assert doc._readonly and doc._zone_handles() is None


def test_a_corners_drag_does_not_rebuild_a_clean_card(doc, tmp_path):
    """A drag changes the scene, and the card rebuilds when what it shows changes: the corners are not
    in what it shows, so a drag leaves the card -- and the keyboard in it -- alone."""
    _shown(doc, tmp_path, toml=_ZONED)
    _open_settings(doc)
    box = doc._settings_getters["name"].__self__
    doc._on_stage_move(("zone_pt", 0, 0), 4990, 5010)
    _settle()
    assert doc._settings_getters["name"].__self__ is box, "the drag rebuilt the card"


def test_the_starts_choice_may_shorten_and_what_it_needs_has_its_own_row(doc, tmp_path):
    """At 150% the Starts row was wider than the pane: the card scrolled sideways and cut off Apply and
    Close (render-caught). The choice box may shorten its words (its floor is under its longest choice,
    in its own font -- Qt's own), and the talk's list and the "!" are on a row of their own, shown only
    when needed: the second row is what made the card fit."""
    _shown(doc, tmp_path)
    _open_settings(doc)
    box = doc.start_kind
    longest = max(box.fontMetrics().horizontalAdvance(box.itemText(i)) for i in range(box.count()))
    assert box.minimumSizeHint().width() < longest, "the choice box holds the card as wide as its words"
    assert doc.start_npc.parentWidget() is doc._start_need is doc.start_bubble.parentWidget()
    assert doc.start_kind.parentWidget() is not doc._start_need
    assert doc._start_need.isHidden()
    _start(doc, "talk", npc="Tam")
    assert not doc._start_need.isHidden()
    _start(doc, "walk")
    assert doc._start_need.isHidden(), "an empty row takes no room"

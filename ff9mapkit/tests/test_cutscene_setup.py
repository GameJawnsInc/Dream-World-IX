"""Fences for setting a cutscene up in the Cutscene tab: WHO is in the scene (the cast strip),
WHERE the room is (its walls on the stage), and a step said in order (who / does / the thing).

The fixture is test_cutscenedoc's (one owner: the GLEN field and its walkmesh). Behaviour and
data only -- no font or width claim -- so offscreen is sound; the pixels are the ``cutscene:doc``
and ``cutscene:walk`` snap surfaces.
"""
from __future__ import annotations

import os
import tomllib

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("FF9MAPKIT_NO_THUMBS", "1")
pytest.importorskip("PySide6")

from PySide6.QtGui import QColor                             # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton      # noqa: E402

from ff9mapkit.editor import forms                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenedoc, cutscenescan as cs, widgets   # noqa: E402
from ff9mapkit.workspace.cutscenedoc import CutsceneDoc      # noqa: E402
from tests.test_cutscenedoc import FIELD_TOML, _fed, _mesh_bytes, _shown, _tags   # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def edits():
    return []


@pytest.fixture
def doc(app, edits):
    d = CutsceneDoc(pick_palette("dark"), on_edit=lambda member, label: edits.append(label))
    yield d
    d.hide()
    d.instruments.setParent(None)


@pytest.fixture(autouse=True)
def _deterministic_qt_teardown(qt_drain):
    """Widgets die parked, with the restage debounce disarmed (test_cutscenedoc's teardown)."""
    yield
    for w in QApplication.topLevelWidgets():
        try:
            t = getattr(w, "_restage_timer", None)
            if t is not None:
                t.stop()
        except RuntimeError:
            pass
    qt_drain()


def _raw():
    return tomllib.loads(FIELD_TOML)


def _chips(doc):
    """The strip's cast names, as shown, in order."""
    return [w.text() for w in doc.cast_strip.findChildren(cutscenedoc.QLabel)
            if w.property("role") == "chip"]


def _add_names(doc):
    return [doc.cast_add.itemData(i) for i in range(1, doc.cast_add.count())]


# ------------------------------------------------------------------ the model (Qt-free)
def test_the_cast_rows_name_the_player_in_words_and_mark_a_stranger():
    raw = _raw()
    raw["cutscene"][0]["actors"] = ["player", "Cid", "Nobody"]
    rows = cs.cast_rows(raw, 0)
    assert [(r["name"], r["label"], r["known"]) for r in rows] == [
        ("player", "The player", True), ("Cid", "Cid", True), ("Nobody", "Nobody", False)]
    assert cs.cast_rows(raw, 1) == [] and cs.cast_rows(raw, 9) == [] and cs.cast_rows({}, 0) == []


def test_the_candidates_are_the_player_then_every_character_not_in_the_scene():
    raw = _raw()
    assert cs.cast_candidates(raw, 0) == [("player", "The player"), ("Tam", "Tam")]
    assert [n for n, _l in cs.cast_candidates(raw, 1)] == ["player", "Cid", "Mira", "Tam"]


def test_adding_and_removing_cast_writes_the_actors_list_and_the_last_one_out_leaves_no_key():
    raw = _raw()
    cs.add_cast(raw, 0, "player")
    cs.add_cast(raw, 0, "player")                      # already there: left alone
    assert raw["cutscene"][0]["actors"] == ["Cid", "Mira", "player"]
    cs.remove_cast(raw, 0, "Cid")
    assert raw["cutscene"][0]["actors"] == ["Mira", "player"]
    steps = list(raw["cutscene"][0]["steps"])
    cs.remove_cast(raw, 0, "Mira")
    cs.remove_cast(raw, 0, "player")
    assert "actors" not in raw["cutscene"][0], "an empty cast is a narration scene: no key"
    assert raw["cutscene"][0]["steps"] == steps, "the steps are never touched"
    cs.add_cast(raw, 1, "Tam")                         # a narration scene gains its first actor
    assert raw["cutscene"][1]["actors"] == ["Tam"]


def test_a_step_can_name_the_marks_the_other_characters_and_the_player_but_not_itself():
    raw = _raw()
    values = [v for v, _lab in cs.step_targets(raw, "Cid")]
    assert values == ["altar", "Mira", "Tam", "@player"], "marks first, then people, then the player"
    assert "Cid" in [v for v, _lab in cs.step_targets(raw, "Mira")]
    assert "@player" not in [v for v, _lab in cs.step_targets(raw, "player")]
    # every name offered is one the build's position registry resolves (the PROBLEMS lane's own set)
    names = cs._target_names(raw)
    assert all(v.removeprefix("@") in names for v in values)
    del raw["player"]                                  # no spawn: "@player" would be unresolvable
    assert "@player" not in [v for v, _lab in cs.step_targets(raw, "Cid")]


def test_the_turn_directions_are_the_games_compass_and_agree_with_the_step_hint():
    by_byte = dict(cs.TURN_CHOICES)
    assert sorted(by_byte) == list(range(0, 256, 32))
    for byte, word in ((0, "south"), (64, "west"), (128, "north"), (192, "east")):
        assert by_byte[byte].lower().startswith(word)
        assert f"{byte}={word}" in forms.STEP_HELP["turn"], "the hint under the box says the same"


def test_the_floor_edges_are_the_walls_of_the_saved_walkmesh(tmp_path):
    p = tmp_path / "GLEN.field.toml"
    p.write_text(FIELD_TOML, encoding="utf-8")
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    edges, err = cs.load_floor(p)
    assert err == "" and edges
    xs = [x for a, b in edges for x in (a[0], b[0])]
    zs = [z for a, b in edges for z in (a[1], b[1])]
    assert (min(xs), max(xs), min(zs), max(zs)) == (-300, 1000, -300, 600), "the room's extent"
    # the slot's two sides are walls (x 640 and 680, z 60..600); the seam under it is not
    assert ((640.0, 600.0), (640.0, 60.0)) in edges or ((640.0, 60.0), (640.0, 600.0)) in edges
    (tmp_path / "walkmesh.bgi").unlink()
    edges, err = cs.load_floor(p)                      # never raises: no floor, and why
    assert edges == [] and err
    assert cs.floor_edges(object()) == []


# ------------------------------------------------------------------ the cast strip
def test_the_strip_shows_who_is_in_the_scene_and_who_can_join(doc, tmp_path):
    _fed(doc, tmp_path)
    assert _chips(doc) == ["Cid", "Mira"]
    assert _add_names(doc) == ["player", "Tam"] and doc.cast_add.isEnabled()
    assert doc.cast_add.itemText(1) == "The player", "the magic word is never shown"
    assert "cast" not in doc.scene_gate.fullText(), "the header no longer repeats the strip"
    doc.rail.setCurrentRow(1)                          # the narration scene
    assert _chips(doc) == [] and _add_names(doc) == ["player", "Cid", "Mira", "Tam"]


def test_picking_someone_adds_them_as_one_undo_step(doc, tmp_path, edits):
    _fed(doc, tmp_path)
    doc.cast_add.activated.emit(1)                     # "The player"
    assert doc._raw["cutscene"][0]["actors"] == ["Cid", "Mira", "player"]
    assert edits == ["add The player to cutscene scene #0"]
    assert _chips(doc) == ["Cid", "Mira", "The player"] and _add_names(doc) == ["Tam"]
    assert doc.cast_add.currentIndex() == 0, "the box is a door, not a value"


def test_the_x_takes_someone_out_and_the_last_one_out_makes_it_narration(doc, tmp_path, edits):
    _fed(doc, tmp_path)
    for _ in range(2):
        out = next(b for b in doc.cast_strip.findChildren(QPushButton)
                   if b.property("role") == "rowtool")
        out.click()
    assert "actors" not in doc._raw["cutscene"][0]
    assert edits == ["remove Cid from cutscene scene #0", "remove Mira from cutscene scene #0"]
    assert _chips(doc) == [] and "narration" in doc.rail.item(0).text()


def test_everyone_in_the_scene_disables_the_box_and_says_where_new_characters_come_from(doc, tmp_path):
    _fed(doc, tmp_path)
    for name in ("player", "Tam"):
        doc._add_cast(name)
    assert not doc.cast_add.isEnabled() and "Editor tab" in doc.cast_add.toolTip()


def test_a_name_that_is_no_character_here_says_so_on_its_chip(doc, tmp_path):
    raw = tomllib.loads(FIELD_TOML.replace('actors = ["Cid", "Mira"]', 'actors = ["Cid", "Ghost"]'))
    doc.show_field("GLEN", raw, None)
    assert _chips(doc) == ["Cid", "Ghost (not in this room)"]


def test_the_strip_waits_for_unapplied_typing_like_every_other_edit(doc, tmp_path, edits):
    _fed(doc, tmp_path)
    doc._edit_step(2)
    doc.editor.value_text.setPlainText("typed and not applied")
    doc._add_cast("Tam")
    assert doc._raw["cutscene"][0]["actors"] == ["Cid", "Mira"] and edits == []
    assert doc.editor.note.text(), "the editor says why the gesture waited"


def test_an_open_clean_step_editor_offers_the_new_cast(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    doc._add_cast("Tam")
    names = [doc.editor.actor.itemText(i) for i in range(doc.editor.actor.count())]
    # the scene's own people first; then, under a rule, who else is in the room (the player)
    assert names == ["Cid", "Mira", "Tam", "", "player"] and doc.editor.actor.currentText() == "Cid"
    assert not doc.has_unsaved(), "offering a new name is not typing"


def test_scene_settings_no_longer_holds_the_cast_and_apply_never_touches_it(doc, tmp_path):
    """The strip owns the cast. Apply manages only the keys the card shows, so a card that has no
    Cast box must not read that as "no cast" and pop the scene's actors."""
    assert "actors" not in [f.key for f in cutscenedoc.SETTINGS_SPEC]
    assert [f.key for f in cutscenedoc.SETTINGS_SPEC] == [
        f.key for f in forms.CUTSCENE_SPEC if f.key != "actors"], "every other key is still there"
    _fed(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    assert "actors" not in doc._settings_getters
    doc._settings_getters["requires_scenario"].__self__.setText("777")
    doc._apply_settings()
    b = doc._raw["cutscene"][0]
    assert b["requires_scenario"] == 777 and b["actors"] == ["Cid", "Mira"]
    doc._add_cast("Tam")                               # a strip edit under an open, clean card
    assert doc.settings_btn.isChecked() and not doc.has_unsaved()


def test_a_scene_switch_rebuilds_the_strip_at_its_full_height_at_once(doc, tmp_path):
    """A layout shows the widgets it was given on the NEXT pass of the event loop; until then the
    strip's height hint was its bare margins, so the column was laid twice and the stage jumped on
    every scene switch (and the split's balance landed a pass late)."""
    _shown(doc, tmp_path)
    w = doc.cast_strip.width()
    full = doc._cast_flow.heightForWidth(w)
    assert full > 10
    doc.rail.setCurrentRow(1)                          # no processEvents: the hint must hold NOW
    assert doc._cast_flow.heightForWidth(w) == full
    doc.rail.setCurrentRow(0)
    assert doc._cast_flow.heightForWidth(w) == full


# ------------------------------------------------------------------ the room on the stage
def test_the_stage_draws_the_rooms_walls_and_frames_the_whole_room(doc, tmp_path):
    _fed(doc, tmp_path)
    assert "floor" not in _tags(doc.canvas), "a hidden tab reads nothing"
    assert doc._floor_busy is None and doc._floor_for is None
    doc.load_floor(sync=True)
    assert _tags(doc.canvas)["floor"] == 1, "one path for every wall"
    pts = doc.canvas._pts()
    assert min(p[1] for p in pts) == -300 and max(p[0] for p in pts) == 1000, \
        "the room is part of what the stage frames"
    room = next(it for it in doc.canvas._scene.items() if it.data(0) == "floor")
    assert all(it.zValue() > room.zValue() for it in doc.canvas._scene.items() if it is not room), \
        "the walls lie under every dot, leg and name"
    assert doc._wmesh is None and not doc._stage_armed, "drawing the room arms no staging check"


def test_the_floor_is_read_once_per_field_and_another_field_never_keeps_it(doc, tmp_path, monkeypatch):
    _fed(doc, tmp_path)
    doc.load_floor(sync=True)
    monkeypatch.setattr(cs, "load_floor",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("disk touched")))
    doc.load_floor(sync=True)                          # same field: already on the stage
    _fed(doc, tmp_path)                                # the same field re-fed (an undo, an edit)
    assert _tags(doc.canvas)["floor"] == 1
    monkeypatch.undo()
    other = tmp_path / "other"
    other.mkdir()
    raw = _raw()
    doc.show_field("ELSEWHERE", raw, other / "ELSEWHERE.field.toml")
    assert "floor" not in _tags(doc.canvas), "the old room is gone before the new one is read"
    doc.load_floor(sync=True)                          # this file has no walkmesh beside it
    assert "floor" not in _tags(doc.canvas) and doc._floor_for is not None, "and it is not re-read"


def test_a_late_floor_for_a_field_no_longer_shown_never_paints(doc, tmp_path):
    _fed(doc, tmp_path)
    stale = (doc._stage_gen, (doc._member, doc._path), [((0.0, 0.0), (9.0, 9.0))])
    doc.show_none()
    doc._finish_floor(stale)
    assert doc.canvas._floor == []


def test_a_staging_check_shows_the_floor_it_just_read(doc, tmp_path):
    _fed(doc, tmp_path)
    doc.stage_now(sync=True)
    assert doc._wmesh is not None and _tags(doc.canvas)["floor"] == 1
    assert doc._floor_for == (doc._member, doc._path)


def test_an_unplaced_narration_scene_stands_in_its_room(doc, tmp_path):
    """Nothing placed used to mean an empty stage and a sentence. The room itself is something to
    show: a scene with no cast, no mark and no spawn still draws where it happens."""
    bare = ('[field]\nid = 4003\nname = "GLEN"\narea = 11\n\n[camera]\nborrow = "c.bgx"\n\n'
            '[walkmesh]\nbgi = "walkmesh.bgi"\n\n[[cutscene]]\nsteps = [ { say = "Dusk." } ]\n')
    _fed(doc, tmp_path, bare)
    assert doc.canvas._empty
    doc.load_floor(sync=True)
    assert not doc.canvas._empty and _tags(doc.canvas)["floor"] == 1


# ------------------------------------------------------------------ who / does / the thing
def test_the_step_editor_asks_who_then_what_then_the_value(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    ed = doc.editor
    chain = ed.tab_chain()
    assert chain[:3] == [ed.actor, ed.kind, ed.value_line]
    lay = ed.layout()
    order = [lay.itemAt(i) for i in range(lay.count())]
    who_does = next(i for i, it in enumerate(order) if it.layout() is not None
                    and it.layout().indexOf(ed.actor) >= 0)
    value = next(i for i, it in enumerate(order) if it.widget() is ed.value_label)
    assert who_does < value, "the actor and the action sit above the value they give meaning to"
    assert ed.value_label.text() == "To where:"


def test_every_step_kind_with_a_value_names_what_the_value_is():
    valued = [k for k, kind in forms.STEP_KIND.items() if kind != forms.BOOL]
    assert sorted(cutscenedoc.VALUE_LABEL) == sorted(valued)
    assert "Value:" not in cutscenedoc.VALUE_LABEL.values()
    assert set(cutscenedoc.PLACE_STEPS) <= set(forms.STEP_KIND)


def test_the_value_label_follows_the_kind(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    ed = doc.editor
    for kind in ("say", "wait", "turn", "path", "animation"):
        ed.set_kind(kind)
        assert ed.value_label.text() == cutscenedoc.VALUE_LABEL[kind]


def _choice_values(ed):
    return [ed.choices.itemData(i) for i in range(1, ed.choices.count())]


def test_a_walk_offers_the_places_it_can_name_and_a_pick_writes_the_box(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)                                  # Cid walks to the altar
    ed = doc.editor
    assert not ed.choices.isHidden() and ed.choices.isEnabled()
    assert _choice_values(ed) == ["altar", "Mira", "Tam", "@player"], "never Cid themself"
    ed.actor.setEditText("Mira")                       # whose step it is decides the list
    assert _choice_values(ed) == ["altar", "Cid", "Tam", "@player"]
    ed.choices.activated.emit(_choice_values(ed).index("Tam") + 1)
    assert ed.value_line.text() == "Tam" and ed.choices.currentIndex() == 0
    assert doc.has_unsaved(), "a pick is typing: Apply commits it"
    doc._apply_step()
    assert doc._raw["cutscene"][0]["steps"][0] == {"walk": "Tam", "actor": "Mira"}


def test_a_blank_actor_is_the_sole_cast_member_and_is_left_out_of_their_own_list(doc, tmp_path):
    raw = tomllib.loads(FIELD_TOML.replace('actors = ["Cid", "Mira"]', 'actors = ["Cid"]')
                        .replace('  { turn = 128, actor = "Mira", with_prev = true },\n', ""))
    doc.show_field("GLEN", raw, None)
    doc._edit_step(0)
    doc.editor.actor.setEditText("")
    assert "Cid" not in _choice_values(doc.editor) and "Mira" in _choice_values(doc.editor)


def test_a_route_pick_adds_a_stop_and_a_turn_pick_writes_the_facing_byte(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    ed = doc.editor
    ed.set_kind("path")
    ed.value_line.setText("altar")
    ed.choices.activated.emit(_choice_values(ed).index("Tam") + 1)
    assert ed.value_line.text() == "altar; Tam"
    ed.set_kind("turn")
    assert _choice_values(ed) == [b for b, _lab in cs.TURN_CHOICES]
    ed.choices.activated.emit(_choice_values(ed).index(192) + 1)
    assert ed.value_line.text() == "192"
    assert ed.read_step()["turn"] == 192


def test_only_place_and_turn_steps_show_the_picker(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    ed = doc.editor
    for kind in forms.STEP_KIND:
        ed.set_kind(kind)
        assert ed.choices.isHidden() == (kind not in (*cutscenedoc.PLACE_STEPS, "turn")), kind


def test_a_room_with_nowhere_to_name_says_what_to_do_instead(doc, tmp_path):
    lone = ('[field]\nid = 4003\nname = "GLEN"\narea = 11\n\n[[npc]]\nname = "Cid"\n'
            'model = "GEO_SUB_F0_CID"\npos = [0, 400]\n\n'
            '[[cutscene]]\nactors = ["Cid"]\nsteps = [ { walk = [10, 20] } ]\n')
    doc.show_field("GLEN", tomllib.loads(lone), None)
    doc._edit_step(0)
    ed = doc.editor
    assert not ed.choices.isHidden() and not ed.choices.isEnabled()
    assert "pick a spot on the stage" in ed.choices.toolTip()


# ------------------------------------------------------------------ the stage folds
# Most steps move nobody, so the stage stands folded to its header and the steps have the pane. It
# opens for what it shows -- a movement step selected or being edited, a pick waiting for its click,
# a stall on this scene, the storyboard -- and the author's own press on the header out-ranks that.
TWO_WALKS = FIELD_TOML.replace(
    '  { say = "Made it to the altar.", speaker = "Cid" },\n',
    '  { say = "Made it to the altar.", speaker = "Cid" },\n'
    '  { walk = [100, 100], actor = "Mira" },\n')


def _open(doc):
    return doc._stage_open and not doc.canvas.isHidden()


def test_the_stage_is_folded_until_a_step_needs_it_and_its_header_says_why(doc, tmp_path):
    _fed(doc, tmp_path)
    assert not _open(doc) and doc.canvas.isHidden()
    assert not doc.stage_toggle.isChecked() and doc.stage_toggle.text().startswith("▸")
    assert "moves or turns someone" in doc.stage_why.fullText()
    assert doc.stage_pane.maximumHeight() == doc._fold_height(), "the pane is its header"


def test_selecting_a_movement_step_opens_it_and_any_other_step_folds_it(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._on_step_select(0)                             # Cid walks to the altar
    assert _open(doc) and doc.stage_toggle.text().startswith("▾")
    assert doc.stage_why.fullText() == "" and doc.stage_pane.maximumHeight() > 10_000
    doc._on_step_select(2)                             # a say line
    assert not _open(doc)
    doc._on_step_select(0)
    doc._on_step_select(0)                             # a second press deselects
    assert doc._selected_step is None and not _open(doc)
    doc._on_step_select(1)                             # a turn: the stage draws the way she faces
    assert _open(doc)


def test_the_step_being_edited_decides_and_a_new_step_counts_once_it_moves_someone(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(2)                                  # a say line: the editor gets the pane
    assert not _open(doc)
    doc._close_editor()
    doc._edit_step(0)                                  # the walk
    assert _open(doc)
    doc._close_editor()
    doc._render()
    doc._on_step_select(0)
    doc._on_step_select(0)                             # nothing selected
    doc._add_step()                                    # a new step starts as a say line
    assert not _open(doc)
    doc.editor.set_kind("walk")
    assert _open(doc), "the moment it becomes a walk"
    doc.editor.set_kind("wait")
    assert not _open(doc)


def test_the_storyboard_and_a_stall_open_it_and_a_clean_check_does_not(doc, tmp_path):
    _fed(doc, tmp_path)
    doc.stage_now(sync=True)                           # the fixture's walk is routed: no stall
    assert not doc._verdicts and not _open(doc)
    doc.board_btn.setChecked(True)
    assert _open(doc)
    doc.board_btn.setChecked(False)
    assert not _open(doc)
    doc._steps()[0]["walk"] = [2000, 2000]             # off the floor
    doc._render()
    doc.stage_now(sync=True)
    assert doc._verdicts and _open(doc), "a stall on this scene is something to look at"
    doc.rail.setCurrentRow(1)                          # the narration scene has no stall
    assert not _open(doc)
    doc.rail.setCurrentRow(0)
    assert _open(doc)


def test_opened_by_hand_it_stays_open_and_closed_by_hand_it_waits_for_something_new(doc, tmp_path):
    _fed(doc, tmp_path, TWO_WALKS)
    doc.stage_toggle.click()                           # opened with nothing selected
    assert _open(doc) and doc._stage_pin
    doc._on_step_select(2)                             # a say line: still open
    assert _open(doc)
    doc.stage_toggle.click()                           # closed by hand
    assert not _open(doc) and not doc._stage_pin
    doc._on_step_select(0)                             # a walk: it opens again (auto is back)
    assert _open(doc)
    doc.stage_toggle.click()                           # closed over THIS walk
    assert not _open(doc)
    doc._render()                                      # a re-render of the same selection
    assert not _open(doc), "it stays closed while what it was closed over is unchanged"
    doc._on_step_select(3)                             # another movement step: something new
    assert _open(doc)


def test_a_pick_and_a_staging_row_open_a_stage_closed_by_hand(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._steps()[0]["walk"] = [2000, 2000]
    doc._render()
    doc._edit_step(0)
    doc.stage_toggle.click()                           # the author folds it over the open walk
    assert not _open(doc)
    doc.editor.pick_btn.click()                        # ...then asks to pick on it
    assert doc.editor.pick_btn.isChecked() and _open(doc)
    doc._stage_picked(10, 20)                          # the pick lands; the walk is still open
    assert _open(doc)
    doc._close_editor()
    doc._render()
    doc.stage_now(sync=True)                           # the explicit check opens it for its stall
    assert _open(doc)
    doc.stage_toggle.click()                           # closed by hand over the stall
    assert not _open(doc)
    doc._on_stage_item(doc.stage_list.item(0))         # a staging row is a door to the stage
    assert _open(doc)


def test_another_field_starts_folded_again_but_keeps_a_stage_opened_by_hand(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._on_step_select(0)
    assert _open(doc)
    doc.show_field("ELSEWHERE", _raw(), None)
    assert not _open(doc), "the selection is the other field's"
    doc.pin_stage(True)
    doc.show_field("GLEN", _raw(), None)
    assert _open(doc), "the author's own choice is not a field's"


def test_a_folded_stage_gives_the_steps_the_pane_and_an_open_one_gets_its_share(doc, tmp_path):
    _shown(doc, tmp_path, stage=False)
    QApplication.processEvents()
    lad, stage = doc._vsplit.sizes()
    assert stage == doc._fold_height() and lad > 5 * stage
    doc._on_step_select(0)
    QApplication.processEvents()
    QApplication.processEvents()
    lad, stage = doc._vsplit.sizes()
    assert stage >= (lad + stage) // 2, "opened, the stage has the half the steps do not need"
    assert doc.canvas.isVisible() and doc.canvas.height() > 100


def test_a_dragged_split_comes_back_with_the_stage(doc, tmp_path):
    _shown(doc, tmp_path, stage=False)
    doc._on_step_select(0)
    QApplication.processEvents()
    total = sum(doc._vsplit.sizes())
    doc._vsplit.setSizes([total - 180, 180])
    doc._split_dragged()                               # the author dragged the handle
    doc._on_step_select(2)                             # folds
    QApplication.processEvents()
    assert doc._vsplit.sizes()[1] == doc._fold_height()
    doc._on_step_select(0)                             # opens: at the author's height
    QApplication.processEvents()
    assert doc._vsplit.sizes()[1] == 180


def test_a_pane_too_short_for_the_open_step_and_the_stage_folds_the_stage(doc, tmp_path):
    """The step editor needs room for the row it edits, Apply and its note. Where it and the
    smallest stage do not both fit, the stage folds and says so -- and a taller window brings it
    back, because a squeeze is not the author's choice."""
    _shown(doc, tmp_path, h=300, stage=False)
    doc._edit_step(0)                                  # the walk: the stage is wanted
    QApplication.processEvents()
    QApplication.processEvents()
    assert not _open(doc) and "no room" in doc.stage_why.fullText()
    assert doc._lscroll.viewport().height() >= doc.PANEL_FLOOR - 20
    doc.pin_stage(True)                                # even opened by hand
    QApplication.processEvents()
    assert not _open(doc) and doc._stage_pin, "the pin is kept; the squeeze only outranks it"
    doc.resize(1000, 700)
    QApplication.processEvents()
    QApplication.processEvents()
    assert _open(doc), "room again: the stage is back"


# ================================================================== batch A: a row is a sentence
# Who does what is said on the row ("Cid walks to altar"), a step nobody can do says so on the row
# and offers the mend, a turn shows which way it looks, and the stage draws the facings.
WHO_TOML = FIELD_TOML.replace('face = 64\n', '').replace(
    'name = "Cid"\nmodel = "GEO_SUB_F0_CID"\npos = [0, 400]\n',
    'name = "Cid"\nmodel = "GEO_SUB_F0_CID"\npos = [0, 400]\nface = 64\n')


def _rows(raw, k=0):
    return cs.ladder_rows(raw, k)


def test_a_row_says_who_does_what_in_words():
    raw = _raw()
    r0, r1, r2 = _rows(raw)
    assert (r0["who"], r0["does"], r0["what"]) == ("Cid", "walks to", "altar")
    assert (r1["who"], r1["does"], r1["what"]) == ("Mira", "turns to face", "north (128)")
    assert (r2["who"], r2["does"], r2["what"]) == ("", "says", "Made it to the altar."), \
        "a line with a speaker name and no actor: the name chip is the speaker's"
    n0, n1 = _rows(raw, 1)[:2]
    assert (n0["does"], n1["does"], n1["what"]) == ("Narration", "Wait", "30 frames")
    assert [r["verb"] for r in (r0, r1, r2)] == ["walk", "turn", "say"], "the file's key is kept"


def test_a_row_reads_a_place_a_route_a_flag_and_the_player_in_words():
    raw = _raw()
    raw["cutscene"][0]["steps"] = [
        {"actor": "player", "walk": "@player"}, {"actor": "Cid", "path": ["altar", [10, 20]]},
        {"set_flag": ["door", 1]}, {"actor": "Cid", "turn": 100}, {"actor": "Mira", "face_player": True}]
    got = [(r["who"], r["does"], r["what"]) for r in _rows(raw)]
    assert got == [("The player", "walks to", "the player"),
                   ("Cid", "walks through", "altar, then 10, 20"),
                   ("", "Set flag", "door to 1"),
                   ("Cid", "turns to face", "100"),
                   ("Mira", "turns to face the player", "")]


def test_a_cast_of_one_does_an_unnamed_actor_step_and_the_row_says_who():
    raw = _raw()
    raw["cutscene"][0]["actors"] = ["Cid"]
    raw["cutscene"][0]["steps"] = [{"walk": "altar"}, {"say": "hm"}]
    walk, say = _rows(raw)
    assert walk["who"] == "Cid" and walk["who_implied"] and not walk["problem"]
    assert say["who"] == "" and say["does"] == "Narration", "an unattributed line stays narration"


ROW_PROBLEMS = [
    # (cast, step, the row's sentence, who would mend it by joining)
    ([], {"walk": "altar"}, "Nobody is in this scene to do this.", ""),
    ([], {"actor": "Tam", "turn": 0}, "Tam is not in this scene.", "Tam"),
    (["Cid", "Mira"], {"walk": "altar"}, "Several people are in this scene: say who does this.", ""),
    (["Cid"], {"actor": "Tam", "walk": "altar"}, "Tam is not in this scene.", "Tam"),
    (["Cid"], {"actor": "Tam", "say": "hi"}, "Tam is not in this scene.", "Tam"),
    (["Cid"], {"actor": "Ghost", "walk": "altar"}, "Ghost is not in this scene.", ""),
    (["Cid"], {"actor": "player", "walk": "altar"}, "", ""),      # the player may act in any cast scene
    (["Cid"], {"walk": "altar"}, "", ""),                         # a cast of one
    ([], {"say": "hi"}, "", ""),
    (["Cid", "Mira"], {"say": "hi"}, "", ""),                     # an unattributed line
]


@pytest.mark.parametrize("cast,step,problem,fix", ROW_PROBLEMS)
def test_a_row_says_what_is_wrong_with_who_does_it_and_the_build_agrees(cast, step, problem, fix):
    """The row's sentence is the tab's; WHETHER there is one is the build's rule. So each case is
    held against the problems lane (the build's own validator for a cast scene): a row flagged
    there is flagged here, and a row the build passes carries no mark."""
    raw = _raw()
    raw["cutscene"] = [{"steps": [step], **({"actors": cast} if cast else {})}]
    row = _rows(raw)[0]
    assert (row["problem"], row["fix_cast"]) == (problem, fix)
    lane = [p for p in cs.scene_problems(raw) if "step 0" in p and
            ("needs someone" in p or "who does it" in p or "not in the cast" in p)]
    assert bool(lane) == bool(problem), (lane, problem)


def test_the_narration_lanes_sentence_names_no_file_syntax():
    raw = _raw()
    probs = [p for p in cs.scene_problems(raw | {"cutscene": [{"steps": [{"walk": "altar"}]}]})]
    assert any("needs someone to do it" in p for p in probs) and not any("actors =" in p for p in probs)


def test_the_facing_number_is_the_compass_the_layout_guide_gives():
    near = lambda a, b: all(abs(x - y) < 1e-9 for x, y in zip(a, b))        # noqa: E731
    assert near(cs.facing_vector(0), (0, -1)), "0 = south: toward the camera, -z"
    assert near(cs.facing_vector(64), (-1, 0)), "64 = west: -x"
    assert near(cs.facing_vector(128), (0, 1)), "128 = north: +z"
    assert near(cs.facing_vector(192), (1, 0)), "192 = east: +x"
    assert all(cs.facing_toward(*cs.facing_vector(b)) == b for b in range(256)), "its own inverse"
    assert cs.facing_toward(0, 0) is None
    assert [cs.turn_name(v) for v in (0, 128, "64", 100, "x")] == \
        ["south (0)", "north (128)", "west (64)", "100", "x"]
    assert [b for b, _lab in cs.TURN_CHOICES] == sorted(cs._TURN_SHORT), "one list of eight"


def test_the_stage_model_carries_where_each_actor_looks():
    raw = tomllib.loads(WHO_TOML)
    m = cs.stage_model(raw, 0)
    assert {c["name"]: c["face"] for c in m["cast"]} == {"Cid": 64, "Mira": None}
    assert m["turns"] == [{"actor": "Mira", "step": 1, "x": -250, "z": -200, "face": 128}]
    assert cs.position_before(m, "Cid", 0) == (0, 400) and cs.position_before(m, "Cid", 1) == (900, 400)
    assert cs.position_before(m, "Tam", 0) is None, "not in the scene: not placed"
    raw["cutscene"][0]["steps"].append({"actor": "Cid", "face_player": True})
    t = cs.stage_model(raw, 0)["turns"][-1]
    assert (t["x"], t["z"]) == (900, 400), "from where the walk left him"
    assert t["face"] == cs.facing_toward(-200 - 900, 500 - 400), "toward the player's spawn"


def test_the_storyboard_ends_each_moment_with_the_way_each_actor_looks():
    raw = tomllib.loads(WHO_TOML)
    b0, b1 = cs.storyboard(raw, ".", None, 0)["beats"]
    # no walkmesh: the walk runs straight east to the altar, so Cid ends facing east; Mira turned north
    assert b0["facing"] == {"Cid": 192, "Mira": 128} and b1["facing"] == b0["facing"]
    raw["cutscene"][0]["steps"] = [{"actor": "Mira", "say": "..."}]
    assert cs.storyboard(raw, ".", None, 0)["beats"][0]["facing"] == {"Cid": 64}, \
        "nobody moved: the facing the room gives, and none for who has none"


# ------------------------------------------------------------------ the row, drawn
def _row_texts(doc, i):
    row = doc.ladder._rows[i]
    labs = sorted((w for w in row.findChildren(cutscenedoc.QLabel) if w.text()), key=lambda w: w.x())
    return [w.fullText() if hasattr(w, "fullText") else w.text() for w in labs]


def test_the_row_draws_the_sentence_and_its_tools_come_after_it(doc, tmp_path):
    _shown(doc, tmp_path)
    assert _row_texts(doc, 0) == ["0", "Cid", "walks to", "altar"]
    assert _row_texts(doc, 1) == ["1", "Mira", "turns to face", "north (128)", "‖ with previous"]
    assert _row_texts(doc, 2) == ["2", "Cid", "says", "Made it to the altar."]
    row = doc.ladder._rows[1]
    tools = [b for b in row.findChildren(QPushButton) if b.property("role") == "rowtool"]
    text_right = max(w.geometry().right() for w in row.findChildren(cutscenedoc.QLabel)
                     if not w.isHidden())          # (a row's stall mark is there, hidden, until a check)
    assert len(tools) == 5 and min(b.x() for b in tools) > text_right, "the sentence comes first"
    assert "Mira turns to face north (128)" in row.accessibleName()


def test_a_step_nobody_can_do_is_marked_on_its_row_and_one_press_mends_it(doc, tmp_path, edits):
    toml = FIELD_TOML.replace('{ say = "Dusk falls over the glen." },',
                              '{ say = "Dusk falls over the glen." },\n  { walk = "altar", actor = "Tam" },')
    _shown(doc, tmp_path, toml=toml)
    doc.rail.setCurrentRow(1)
    QApplication.processEvents()
    i = next(r["idx"] for r in cs.ladder_rows(doc._raw, 1) if r["verb"] == "walk")
    row = doc.ladder._rows[i]
    assert any(w.property("tool") == "problem" and "Tam is not in this scene." in w.toolTip()
               for w in row.findChildren(cutscenedoc.QLabel)), "the mark carries the sentence"
    fix = next(b for b in row.findChildren(QPushButton) if b.property("tool") == "cast")
    assert fix.accessibleName() == "Add Tam to the scene" and "Tam is not in this scene." in fix.toolTip()
    assert "not in this scene" not in _row_texts(doc, i), "the mend says it: one thing beside the mark"
    n = len(edits)
    fix.click()
    assert doc._raw["cutscene"][1]["actors"] == ["Tam"] and len(edits) == n + 1
    assert not cs.ladder_rows(doc._raw, 1)[i]["problem"]
    assert not any(w.property("tool") == "problem" for w in doc.ladder._rows[i].findChildren(cutscenedoc.QLabel)),         "the mended row carries no mark"
    # a step nobody at all can do has no mend to offer: the row says the problem in words
    doc._steps().append({"walk": "altar"})
    doc._raw["cutscene"][1].pop("actors")
    doc._render()
    j = len(doc._steps()) - 1
    assert "nobody to do this" in _row_texts(doc, j)
    assert not [b for b in doc.ladder._rows[j].findChildren(QPushButton) if b.property("tool") == "cast"]


# ------------------------------------------------------------------ who, in the step editor
def test_the_who_box_offers_the_room_and_says_when_somebody_would_join(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    box = doc.editor.actor
    assert [box.itemText(i) for i in range(box.count())] == ["Cid", "Mira", "", "player", "Tam"]
    assert doc.editor.who_note.isHidden() and not doc.editor.who_note.text()
    box.setEditText("Tam")
    assert "Tam is not in this scene yet" in doc.editor.who_note.text()
    assert not doc.editor.who_note.isHidden()
    box.setEditText("player")
    assert "The player is not in this scene yet" in doc.editor.who_note.text()
    box.setEditText("Mira")
    assert doc.editor.who_note.isHidden(), "somebody of the scene: nothing to say"
    box.setEditText("Ghost")
    assert doc.editor.who_note.isHidden(), "nobody of this room: the problems lane's, not a join"


def test_applying_a_step_for_somebody_outside_the_scene_puts_them_in_it_in_one_edit(doc, tmp_path, edits):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    doc.editor.actor.setEditText("Tam")
    n = len(edits)
    doc.editor.apply_btn.click()
    assert doc._raw["cutscene"][0]["actors"] == ["Cid", "Mira", "Tam"]
    assert doc._raw["cutscene"][0]["steps"][0]["actor"] == "Tam"
    assert len(edits) == n + 1 and "Tam joins the scene" in edits[-1], "one edit: one Ctrl+Z"
    assert "Tam" in _chips(doc) and doc.editor.who_note.isHidden()
    assert not doc.has_unsaved(), "what is shown is applied"
    doc.editor.apply_btn.click()                       # again: she is in it now, nothing joins
    assert doc._raw["cutscene"][0]["actors"] == ["Cid", "Mira", "Tam"]
    assert "joins the scene" not in edits[-1]


def test_a_new_step_for_somebody_outside_a_narration_scene_gives_the_scene_its_first_member(doc, tmp_path):
    _fed(doc, tmp_path)
    doc.rail.setCurrentRow(1)
    doc._add_step()
    ed = doc.editor
    ed.set_kind("walk")
    ed.actor.setEditText("Cid")
    ed.value_line.setText("altar")
    ed.apply_btn.click()
    assert doc._raw["cutscene"][1]["actors"] == ["Cid"]
    assert not any(r["problem"] for r in cs.ladder_rows(doc._raw, 1))


def test_the_who_box_says_what_leaving_it_blank_means_for_this_kind_of_step(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._add_step()
    ed, hint = doc.editor, lambda: doc.editor.actor.lineEdit().placeholderText()   # noqa: E731
    assert hint() == cutscenedoc.WHO_BLANK["text"]     # a new step opens as a line
    ed.set_kind("walk")
    assert hint() == cutscenedoc.WHO_BLANK["acts"]
    ed.set_kind("wait")
    assert hint() == cutscenedoc.WHO_BLANK["none"]


# ------------------------------------------------------------------ a turn shows its direction
def test_a_turns_direction_box_shows_the_direction_the_number_is(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(1)                                  # Mira turns to 128
    ed = doc.editor
    assert ed.choices.currentData() == 128 and ed.choices.currentText().startswith("North")
    ed.value_line.setText("64")
    assert ed.choices.currentText().startswith("West")
    ed.value_line.setText("100")                       # no compass point
    assert ed.choices.currentIndex() == 0
    i = ed.choices.findData(192)
    ed.choices.setCurrentIndex(i)
    ed.choices.activated.emit(i)                       # the author picks East
    assert ed.value_line.text() == "192" and ed.choices.currentData() == 192, "the pick stays shown"
    ed.set_kind("walk")
    i = ed.choices.findData("altar")
    ed.choices.setCurrentIndex(i)
    ed.choices.activated.emit(i)
    assert ed.value_line.text() == "altar" and ed.choices.currentIndex() == 0, "a place box is a door"


def test_the_stage_opens_for_a_turn_and_draws_it_and_the_turn_being_typed(doc, tmp_path):
    _shown(doc, tmp_path, toml=WHO_TOML, stage=False)
    assert not _open(doc)
    doc._on_step_select(1)
    QApplication.processEvents()
    assert _open(doc), "a turn is something the stage shows"
    tags = _tags(doc.canvas)
    assert tags["facing-start"] == 1, "Cid has a facing in the room; Mira has none"
    assert tags["facing"] == 1, "the selected turn, on its actor"
    doc._on_step_select(1)                             # deselect
    assert _tags(doc.canvas)["facing"] == 0
    doc._edit_step(1)
    assert doc.canvas._facing_preview == {"x": -250, "z": -200, "face": 128, "step": 1}
    assert _tags(doc.canvas)["facing"] == 1, "the editor's turn stands in for the step it edits"
    doc.editor.value_line.setText("64")
    assert doc.canvas._facing_preview["face"] == 64, "as typed, before Apply"
    assert doc._raw["cutscene"][0]["steps"][1]["turn"] == 128
    doc.editor.value_line.setText("north")             # no number: nothing to draw
    assert doc.canvas._facing_preview is None
    doc.editor.value_line.setText("64")
    doc.editor.set_kind("say")
    assert doc.canvas._facing_preview is None, "no longer a turn"
    doc.editor.set_kind("turn")
    doc._close_editor()
    assert doc.canvas._facing_preview is None, "the editor is gone, and so is what it held"


def test_the_storyboard_draws_each_actor_looking_the_way_the_moment_leaves_them(doc, tmp_path):
    _shown(doc, tmp_path, toml=WHO_TOML, stage=False)
    doc.stage_now(sync=True)
    doc.board_btn.setChecked(True)
    QApplication.processEvents()
    tags = _tags(doc.canvas)
    assert tags["facing"] == 2 and tags["facing-start"] == 0, "Cid after his walk, Mira after her turn"


# ================================================================== batch B: plain words, grouped
# types, named scenes. The tab says when a scene plays and what a step type does in the author's
# words; the type box is grouped; a scene can carry a name; what is done to a scene sits with the
# scene list.
def test_when_a_scene_plays_is_a_sentence_that_says_once_or_every_visit():
    assert cs.when_text({}) == "plays the first time you enter the field"
    assert cs.when_text({"once": False}) == "plays every time you enter the field"
    assert cs.when_text({"requires_scenario": 100}) == "plays at beat 100, once"
    assert cs.when_text({"requires_scenario": 100, "once": False}) == "plays at beat 100, on every visit"
    assert cs.when_text({"requires_flag": "met_cid"}) == "needs flag met_cid, once"
    rows = cs.scene_rows(_raw())
    assert [r["when"] for r in rows] == ["plays at beat 100, once", "plays at beat 300, once"]
    assert [r["name"] for r in rows] == ["", ""]
    assert cs.scene_name({"name": "  Arrival "}) == "Arrival" and cs.scene_name({"name": 3}) == ""


def test_a_scene_name_is_a_key_the_build_accepts_and_the_settings_card_writes(doc, tmp_path):
    from ff9mapkit import fieldschema
    assert [f.key for f in forms.CUTSCENE_SPEC][0] == "name"
    raw, p = _fed(doc, tmp_path)
    doc.settings_btn.setChecked(True)
    doc._settings_getters["name"].__self__.setText("Arrival at the altar")
    doc._apply_settings()
    assert doc._raw["cutscene"][0]["name"] == "Arrival at the altar"
    assert doc.scene_title.text() == "scene #0 · Arrival at the altar"
    assert doc.rail.item(0).text() == "#0 · Arrival at the altar\nbeat 100 · 3 steps"
    assert "name: Arrival at the altar" in doc.rail.item(0).toolTip()
    assert doc.rail.item(1).text() == "#1 · beat 300\n2 steps · narration", "an unnamed scene: as before"
    # the unknown-key check passes the name (a key the form writes is legal by construction)
    named = tmp_path / "NAMED.field.toml"
    named.write_text(FIELD_TOML.replace("[[cutscene]]\n", '[[cutscene]]\nname = "Arrival"\n', 1),
                     encoding="utf-8")
    (tmp_path / "walkmesh.bgi").write_bytes(_mesh_bytes())
    assert not [m for m in fieldschema.check_path(named) if "'name'" in m]
    doc._settings_getters["name"].__self__.setText("")
    doc._apply_settings()
    assert "name" not in doc._raw["cutscene"][0], "cleared: the key goes"


def test_the_header_and_the_list_say_when_in_words(doc, tmp_path):
    _fed(doc, tmp_path)
    assert doc.scene_gate.fullText() == "plays at beat 100, once"
    assert doc.head_sum.fullText() == "2 scenes · at most one plays each time the field loads"
    doc._raw["cutscene"][1].pop("requires_scenario")
    doc._raw["cutscene"][1]["once"] = False
    doc._render()
    assert doc.rail.item(1).text().startswith("#1 · any time\n")
    assert "plays every time you enter the field" in doc.rail.item(1).toolTip()
    doc.rail.setCurrentRow(1)
    assert doc.scene_gate.fullText() == "plays every time you enter the field"


def test_the_guide_pages_speak_of_the_tab_not_of_the_file(doc, tmp_path):
    def words(page):
        return " ".join(w.text() for w in page.findChildren(cutscenedoc.QLabel))
    front = words(doc._guide_page)
    _fed(doc, tmp_path, FIELD_TOML.split("[[cutscene]]")[0])
    empty = words(doc._guide_page)
    assert doc._stack.currentWidget() is doc._guide_page and "no cutscene yet" in empty
    for text in (front, empty):
        assert "[[" not in text and "actors" not in text and "dispatch" not in text, text
    assert "row above the steps" in empty, "where the people are added"


def test_every_step_type_is_in_one_group_and_the_box_offers_each_once(doc, tmp_path):
    grouped = [k for _t, kinds in forms.STEP_GROUPS for k in kinds]
    assert sorted(grouped) == sorted(forms.STEP_KIND), "each kind in exactly one group"
    assert set(forms.STEP_LABEL) == set(forms.STEP_KIND)
    _fed(doc, tmp_path)
    box = doc.editor.kind
    kinds = [box.itemData(i) for i in range(box.count())]
    assert sorted(k for k in kinds if k) == sorted(forms.STEP_KIND), "every kind, once"
    heads = [i for i, k in enumerate(kinds) if k is None]
    assert [box.itemText(i) for i in heads] == [t for t, _k in forms.STEP_GROUPS]
    from PySide6.QtCore import Qt
    assert all(not (box.model().item(i).flags() & Qt.ItemFlag.ItemIsSelectable) for i in heads), \
        "a group's title cannot be picked"
    assert [k for k in kinds if k][:3] == ["say", "open", "walk"], "talk first, then moving"
    assert box.itemText(box.findData("turn")).strip() == "Turn to face a direction"


def test_a_step_of_every_type_opens_on_its_own_type(doc, tmp_path):
    _fed(doc, tmp_path)
    ed = doc.editor
    for k in forms.STEP_KIND:
        value = {"say": "x", "open": "x", "set_flag": ["f", 1], "walk": "altar", "teleport": "altar",
                 "path": ["altar"], "animation": "0", "raise": True, "face_player": True}.get(k, 1)
        ed.open_step(0, 0, {k: value}, ["Cid"])
        assert ed.current_kind() == k and ed.kind.currentData() == k
    ed.open_step(0, None, {}, ["Cid"], insert_at=0)
    assert ed.current_kind() == "say", "a new step opens as a line"
    ed.set_kind("no_such_kind")
    assert ed.kind.currentData() == "say", "an unknown kind lands on the first real row, never a title"


def test_what_is_done_to_a_scene_sits_with_the_scene_list(doc, tmp_path, edits):
    _fed(doc, tmp_path)
    col = doc.rail.parentWidget()
    assert all(col.isAncestorOf(b) for b in (doc.add_scene_btn, doc.dup_scene_btn, doc.del_scene_btn))
    assert not doc.scene_bar.isAncestorOf(doc.dup_scene_btn)
    assert (doc.dup_scene_btn.accessibleName(), doc.del_scene_btn.accessibleName()) == \
        ("Duplicate the selected scene", "Delete the selected scene")
    # the pair never widens the list: the column's floor is the list's and Add scene's, as before
    assert col.minimumSizeHint().width() == max(doc.rail.minimumSizeHint().width(),
                                                doc.add_scene_btn.minimumSizeHint().width())
    texts = [t for t, _cb in doc._rail_actions()]
    assert texts == ["Name, and when it plays…", "Duplicate scene", "Delete scene"]
    acts = dict(doc._rail_actions())
    acts["Duplicate scene"]()
    assert len(doc._raw["cutscene"]) == 3
    acts["Delete scene"]()
    assert len(doc._raw["cutscene"]) == 2
    acts["Name, and when it plays…"]()
    assert doc.settings_btn.isChecked()


# The row's tools at every text size, natively, in gui_snap's own 1280 px window (offscreen stubs the
# font database: every width it reports is fiction, and this is a claim about widths).
_ROW_CHILD = r"""
import importlib.util
from types import SimpleNamespace
spec = importlib.util.spec_from_file_location("gui_snap", str(Path(os.getcwd()).parent / "tools" / "gui_snap.py"))
gs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gs)                      # native or nothing: it refuses offscreen
print("QT-PLATFORM-UP", flush=True)
import ff9mapkit
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QPushButton
seen, SCALE = {}, [100]


def measure(ctx, name, w):
    d = getattr(w, "cutscene_doc", None)
    if d is None or name not in ("cutscene-doc", "cutscene-nobody"):
        return
    gs._settle()
    vp = d._lscroll.viewport()
    over = []
    for i, row in enumerate(d.ladder._rows):
        for b in row.findChildren(QPushButton):
            if b.property("tool") and b.mapTo(vp, QPoint(b.width(), 0)).x() > vp.width():
                over.append([i, str(b.property("tool"))])
    seen[f"{name} {SCALE[0]}"] = {"hmax": d._lscroll.horizontalScrollBar().maximum(),
                                  "viewport": vp.width(), "rows": len(d.ladder._rows), "over": over}


gs._grab = measure                               # the child's own module name: no PNG, no report
for s in (100, 110, 125, 150):
    SCALE[0] = s
    ctx = gs._Ctx(SimpleNamespace(theme="nord", scale=s, guided="guided", width=1280, height=850,
                                  out=str(TMP / "snaps")))
    gs.snap_cutscene(ctx, "doc")
    gs.snap_cutscene(ctx, "nobody")
print(json.dumps({"platform": gs.app.platformName(), "file": ff9mapkit.__file__, "seen": seen}))
"""


def test_every_row_tool_stays_on_screen_at_every_text_size_natively(tmp_path):
    """Snap-caught at 150%: with the tools at the row's END, a row whose notes had fixed widths made
    the ladder scroll sideways and put Remove (then Duplicate, then the mend) out of reach -- the
    law the tools used to sit left for. Now every part of a row but its number, its name chips and
    its tools gives way (the "what", then the notes and the verb, down to an ellipsis; the mend
    button down to "Add"). Natively, through tools/gui_snap.py's own window, at 100/110/125/150%:
    ``cutscene:doc`` (a parallel row) and ``cutscene:nobody`` (a problem row with a mend, and one
    without) have nothing to scroll sideways and every tool inside the pane."""
    import json
    from tests.test_workspace_stage_text_b9 import _CHILD_PINS, _native
    out = _native(_CHILD_PINS + _ROW_CHILD, tmp_path, json.dumps([0, 0, 0, 0, 0]))
    seen = out["seen"]
    assert set(seen) == {f"{k} {s}" for k in ("cutscene-doc", "cutscene-nobody")
                         for s in (100, 110, 125, 150)}, sorted(seen)
    assert seen["cutscene-nobody 150"]["rows"] == 5, "premise: the problem rows are on show"
    for key, m in seen.items():
        assert m["hmax"] == 0 and m["over"] == [], f"{key}: {m}"


# ============================================================================================
# Batch C: the step's extra options as small fields, pickers in Scene settings, the stage's key
# ============================================================================================
def _drawer(doc, tmp_path, step):
    _fed(doc, tmp_path)
    doc.resize(1100, 800)
    doc.show()
    doc._edit_step(step)
    ed = doc.editor
    ed.extras.toggle_button.setChecked(True)
    QApplication.processEvents()
    return ed


def test_the_extra_options_are_small_fields_that_say_what_blank_means(doc, tmp_path):
    """The drawer was seven full-width boxes in a column with the engine's tags in their labels: a
    typing speed got a paragraph's width and the drawer was taller than the pane. Each field is now
    as wide as what it holds, they flow and wrap, a blank box says what blank means, and the tags
    are in the tooltips."""
    from ff9mapkit.content import text as wtext
    ed = _drawer(doc, tmp_path, 2)                 # the say step
    assert "&" not in ed.extras.toggle_button.text(), "an & in a button's text paints as a mnemonic"
    assert isinstance(ed._extras_flow, widgets.FlowLayout)
    fields = {k: getattr(ed, f"x_{k}") for k in
              ("speaker", "tail", "style", "window", "speed", "duration", "signal")}
    assert all(f.isVisible() for f in fields.values())
    for k, f in fields.items():
        lab = ed._extra_rows[k][0]
        assert lab.isVisible() and "[" not in lab.text() and not lab.text().endswith(":"), (k, lab.text())
        assert f.placeholderText(), f"{k}: a blank box says what blank means"
        assert f.minimumWidth() == f.maximumWidth() < ed.width() // 3, f"{k}: sized to what it holds"
    assert fields["speed"].width() < fields["speaker"].width(), "a number is narrower than a name"
    assert (fields["style"].placeholderText(), fields["duration"].placeholderText()) == ("bubble", "never")
    for tag, box in (("[SPED", ed.x_speed), ("[TIME=n]", ed.x_duration), ("[IMME]", ed.x_instant),
                     ("[TIME=-1]", ed.x_hold)):
        assert tag in box.toolTip(), f"{tag}: the engine's tag is still said, in the tooltip"
    # the two name boxes complete from the build's own vocabulary
    assert set(ed.x_tail.completer().model().stringList()) == set(wtext.TAIL_CODES)
    assert ed.x_style.completer().model().stringList() == list(wtext.STYLE_NAMES)
    # it flows: more than one field to a line, and fewer lines in a wider editor
    tops = {f.mapTo(ed, f.rect().topLeft()).y() for f in fields.values()}
    assert len(tops) < len(fields), "every field on a line of its own is the old column"
    # the tick boxes stand together and read as sentences
    assert ed.x_instant.parentWidget() is ed.x_hold.parentWidget()
    assert (ed.x_instant.text(), ed.x_hold.text()) == ("Appears fully drawn", "Stays up until a step closes it")
    # Tab still reaches every one of them, in reading order, before Apply
    chain = ed.tab_chain()
    order = [chain.index(w) for w in (*fields.values(), ed.x_instant, ed.x_hold, ed.apply_btn)]
    assert order == sorted(order)


def test_a_walk_shows_only_its_speed_and_the_drawer_closes_up_around_it(doc, tmp_path):
    ed = _drawer(doc, tmp_path, 0)                 # the walk step
    shown = [k for k, (_lab, cell) in ed._extra_rows.items() if cell.isVisible()]
    assert shown == ["speed"], shown
    assert ed._extra_rows["speed"][0].text() == "Walk speed (units a frame)"
    walk_h = ed.extras.sizeHint().height()
    ed.set_kind("say")
    QApplication.processEvents()
    assert ed._extra_rows["speed"][0].text() == "Typing speed"
    assert all(cell.isVisible() for _lab, cell in ed._extra_rows.values())
    assert ed.extras.sizeHint().height() >= walk_h


def test_the_extra_fields_follow_the_text_size(doc, tmp_path):
    """Sized in characters of the field's own font: measured once they would keep the 100% widths
    at every text size (the dialogue box's own lesson, and the same call re-measures both)."""
    ed = _drawer(doc, tmp_path, 2)
    before = ed.x_speaker.width()
    f = ed.x_speaker.font()
    f.setPointSizeF(f.pointSizeF() * 1.5)
    ed.x_speaker.setFont(f)
    ed.fit_text_box()
    assert ed.x_speaker.maximumWidth() > before


def test_the_closed_type_box_shows_its_choice_without_the_lists_indent(doc, tmp_path):
    """The list indents each type under its group; in the closed box that indent read as a value
    out of line with the boxes around it. The box paints the same pixels as a plain one holding the
    trimmed words."""
    from PySide6.QtWidgets import QComboBox
    ed = _drawer(doc, tmp_path, 0)
    assert ed.kind.currentText().startswith("    "), "premise: the list's row is indented"
    plain = QComboBox(ed.kind.parentWidget())
    plain.addItem(ed.kind.currentText().strip())
    plain.setGeometry(ed.kind.geometry())
    plain.show()
    QApplication.processEvents()
    try:
        assert ed.kind.grab().toImage() == plain.grab().toImage()
    finally:
        plain.hide()
        plain.setParent(None)
        plain.deleteLater()


# -- pickers in Scene settings ---------------------------------------------------------------
def test_the_settings_form_can_browse_beats_flags_and_the_warp(doc, tmp_path):
    """Requires beat / Then set beat / Then set flags / Then warp to field were bare boxes: the
    author had to know a beat's number and a flag's name. Each has a Browse now, and what it writes
    is what the box's parser takes."""
    from PySide6.QtWidgets import QPushButton
    cat = {f.key: f.catalog for f in forms.CUTSCENE_SPEC}
    assert (cat["requires_scenario"], cat["set_scenario"], cat["set_flags"], cat["then_warp"]) == \
        ("beat", "beat", "flag", "field")
    by_key = {f.key: f for f in forms.CUTSCENE_SPEC}
    assert not forms.tk_browsable(by_key["requires_scenario"]), "the older editor has no beat picker"
    assert forms.tk_browsable(by_key["set_flags"]) and forms.tk_browsable(by_key["then_warp"])
    assert forms.wants_id(by_key["then_warp"]), "a field is written as its id"
    calls, answer = [], {}

    def pick(catalog, current, **kw):
        calls.append((catalog, current, kw))
        return answer.get(catalog)

    _fed(doc, tmp_path)
    doc.pick = pick
    doc.settings_btn.setChecked(True)
    QApplication.processEvents()
    browse = {b.accessibleName(): b for b in doc.settings_card.findChildren(QPushButton)
              if b.accessibleName().startswith("Browse ")}
    assert {"Browse Requires beat", "Browse Then set beat", "Browse Then set flags",
            "Browse Then warp to field"} <= set(browse), sorted(browse)
    box = {k: doc._settings_getters[k].__self__ for k in
           ("requires_scenario", "set_flags", "then_warp")}
    assert box["requires_scenario"].placeholderText() == "a beat number or an area name"
    assert box["set_flags"].placeholderText() == "name, 1; other, 0"
    # a beat: the picker opens on the whole list (the box's number is no search), and its answer
    # replaces the box; no model is asked for (that is the animation pickers' question)
    answer["beat"] = "2500"
    browse["Browse Requires beat"].click()
    assert calls[-1] == ("beat", "", {"want_id": False})
    assert box["requires_scenario"].text() == "2500"
    # a flag JOINS the list, set to 1; one already there is left as it stands
    box["set_flags"].setText("door_open, 0")
    answer["flag"] = "met_tam"
    browse["Browse Then set flags"].click()
    assert calls[-1][:2] == ("flag", "")
    assert box["set_flags"].text() == "door_open, 0; met_tam, 1"
    answer["flag"] = "door_open"
    browse["Browse Then set flags"].click()
    assert box["set_flags"].text() == "door_open, 0; met_tam, 1"
    assert forms.parse_flagdictlist(box["set_flags"].text()), "what the picker wrote parses"
    # the warp: the member's id
    answer["field"] = "4005"
    browse["Browse Then warp to field"].click()
    assert calls[-1] == ("field", "", {"want_id": True}) and box["then_warp"].text() == "4005"
    doc._apply_settings()
    sc = doc._raw["cutscene"][0]
    assert (sc["requires_scenario"], sc["then_warp"]) == (2500, 4005)


def test_the_beat_list_is_the_games_story_table_and_a_pick_writes_the_number(app, monkeypatch):
    """A beat is written as its NUMBER: an area name resolves to the lowest beat of that area, so
    the second "Evil Forest" beat picked by name would write the first."""
    from ff9mapkit import flags
    from ff9mapkit.workspace import forms_qt
    entries = forms_qt.beat_entries()
    assert [e.ident for e in entries] == sorted(flags.SCENARIO_MILESTONES)
    assert len({e.name for e in entries}) == len(entries), "twin areas are told apart"
    assert all(e.name.startswith(f"{e.ident} · ") for e in entries)
    twin = [e for e in entries if e.name.endswith("Evil Forest")]
    assert len(twin) > 1 and flags.resolve_scenario("Evil Forest") == twin[0].ident, "premise"
    seen = {}

    def drive(dlg, result, always=False):          # the author: search, take the SECOND twin
        try:
            seen["title"], seen["all"] = dlg.windowTitle(), dlg.lst.count()
            dlg.q.setText("evil forest")
            dlg._refresh()
            seen["hits"] = dlg.lst.count()
            dlg.lst.setCurrentRow(1)
            dlg._ok()
            return result()
        finally:
            dlg.hide()
            dlg.deleteLater()

    monkeypatch.setattr(forms_qt.widgets, "exec_and_free", drive)
    assert forms_qt.pick_beat(None, "", pick_palette("dark")) == str(twin[1].ident)
    assert seen == {"title": "Pick a story beat", "all": len(entries), "hits": len(twin)}


def test_the_shell_sends_a_beat_browse_to_the_beat_list(monkeypatch):
    """The call site: ``beat`` is no Info Hub kind, and an unknown kind reaching the catalog picker
    opens a list of nothing."""
    from types import SimpleNamespace
    from ff9mapkit.workspace import shell
    seen = []
    monkeypatch.setattr(shell, "pick_beat", lambda parent, current, pal: seen.append(current) or "2600")
    monkeypatch.setattr(shell, "pick_catalog", lambda *a, **k: pytest.fail("the Hub picker was asked"))
    me = SimpleNamespace(pal={})
    assert shell.Workspace._pick(me, "beat", "", want_id=False) == "2600" and seen == [""]


def test_the_settings_help_is_in_plain_words(doc):
    helps = " ".join(f.help for f in forms.CUTSCENE_SPEC if not f.advanced)
    for jargon in ("ScenarioCounter", "name/idx", "once-gate", "forced-ATE", "[[npc]]"):
        assert jargon not in helps.replace('[[npc]] names (and/or "player")', ""), jargon
    by_key = {f.key: f for f in forms.CUTSCENE_SPEC}
    assert by_key["requires_scenario"].help ==         "only plays while the story is at this beat, not before or after; blank = at any beat"


# -- the stage's key --------------------------------------------------------------------------
def test_the_stage_header_says_what_the_marks_mean_while_it_is_open(doc, tmp_path):
    """The stage drew six kinds of mark and named none: a teal dot, a grey dot, a ring, a small
    ring, a line, an arrow. The header -- which said why the stage was shut -- says what they are
    while it is open."""
    from ff9mapkit.workspace.cutscenedoc import BOARD_KEY, STAGE_KEY
    _fed(doc, tmp_path)
    doc.resize(1400, 800)
    doc.show()
    doc.pin_stage(True)
    QApplication.processEvents()
    key = doc.stage_key
    assert key.isVisible() and not doc.stage_why.isVisible()
    # the hint tier's size, at the dial: painted text hears no stylesheet (at body size the key
    # fitted two of its seven entries at 150%)
    from ff9mapkit.workspace import style
    assert key._font().pixelSize() == style.type_px("type_caption", 100)
    wide = key.sizeHint().width()
    doc.set_scale(150)
    assert key._font().pixelSize() == style.type_px("type_caption", 150) and key.sizeHint().width() > wide
    doc.set_scale(100)
    assert key._items == STAGE_KEY
    for _shape, tok, words in STAGE_KEY + BOARD_KEY:
        assert tok in doc.pal, f"{tok}: the key paints from the stage's own palette"
        assert words[0].islower() and len(words) < 24
    assert all(words in key.toolTip() and words in key.accessibleDescription()
               for _s, _t, words in STAGE_KEY), "every entry is in words, whatever fits"
    # it takes spare width only: it never floors the header, and drops whole entries when squeezed
    assert key.minimumSizeHint().width() == 0
    key.resize(key.sizeHint().width(), key.height())
    key.grab()
    assert key.shown() == len(STAGE_KEY)
    key.resize(key.sizeHint().width() // 3, key.height())
    key.grab()
    assert 0 < key.shown() < len(STAGE_KEY)
    # the storyboard draws other marks, so the key changes with it
    doc.board_btn.setChecked(True)
    QApplication.processEvents()
    assert key._items == BOARD_KEY
    doc.board_btn.setChecked(False)
    doc.pin_stage(False)
    QApplication.processEvents()
    assert not key.isVisible() and doc.stage_why.isVisible() and doc.stage_why.fullText()


def test_the_key_names_the_marks_the_stage_draws(doc, tmp_path):
    """The key and the stage must not drift: each scene-mode entry's colour is the colour of the
    mark it stands for on the drawn stage (read from the scene's own items)."""
    from ff9mapkit.workspace.cutscenedoc import STAGE_KEY
    _fed(doc, tmp_path)
    doc.resize(1200, 800)
    doc.show()
    doc.pin_stage(True)
    QApplication.processEvents()
    tok = {words: t for _s, t, words in STAGE_KEY}
    drawn = {}
    for it in doc.canvas._scene.items():
        tag = it.data(0)
        if tag in ("post", "npc", "player", "marker", "leg") and tag not in drawn:
            kids = it.childItems() or [it]
            drawn[tag] = kids[0].pen().color().name()
    want = {"post": "in the scene", "npc": "others", "player": "player's start",
            "marker": "a place", "leg": "a walk"}
    assert set(drawn) == set(want), sorted(drawn)
    for tag, words in want.items():
        assert drawn[tag] == QColor(doc.pal[tok[words]]).name(), (tag, words)


# ------------------------------------------------------------------ a problem shows on the step it is about
_LOST = FIELD_TOML.replace('  { say = "Made it to the altar.", speaker = "Cid" },\n',
                           '  { say = "Made it to the altar.", speaker = "Cid" },\n'
                           '  { walk = "far_door", actor = "Cid" },\n')
_STALL = ("[cutscene] #0 step 0: walk target (2000, 2000) is off the walkmesh -- the actor can't "
          "reach it and the scene will stall. Aim at a floor point / marker.")


def _marks(doc, i, tool):
    return [w for w in doc.ladder._rows[i].findChildren(cutscenedoc.QLabel)
            if w.property("tool") == tool and not w.isHidden()]


def test_a_walk_to_a_place_that_is_not_there_is_marked_on_its_row(doc, tmp_path):
    """The rows marked only a step nobody could do; a walk to a name the room does not have looked
    fine on its row and was said in another column, in the build's words."""
    assert _LOST != FIELD_TOML
    _shown(doc, tmp_path, toml=_LOST)
    assert not any(_marks(doc, i, "problem") for i in range(3)), "the three good steps carry no mark"
    mark = _marks(doc, 3, "problem")
    assert len(mark) == 1 and mark[0].toolTip().startswith('"far_door" is not a place in this room.')
    assert "It can go to:" in mark[0].toolTip() and "altar" in mark[0].toolTip()
    assert _row_texts(doc, 3)[-1] == "no such place"
    assert "is not a place in this room" in doc.ladder._rows[3].accessibleName()
    doc._on_step_select(0)                             # selecting a step rebuilds the rows: the mark stays
    assert len(_marks(doc, 3, "problem")) == 1 and _row_texts(doc, 3)[-1] == "no such place"


def test_the_problems_list_says_it_plainly_and_a_row_is_a_door_to_its_step(doc, tmp_path):
    doc.instruments.setAttribute(cutscenedoc.Qt.WidgetAttribute.WA_DontShowOnScreen)
    doc.instruments.resize(260, 600)
    doc.instruments.show()
    _shown(doc, tmp_path, toml=_LOST, stage=False)
    lst = doc.problems_list
    assert lst.count() == 1 and not lst.isHidden()
    it = lst.item(0)
    assert it.text() == 'Scene #0, step 3: "far_door" is not a place in this room.'
    assert "It can go to:" in it.toolTip() and "Click to go there." in it.toolTip()
    assert "The build says: scene #0: step 3: movement target 'far_door'" in it.toolTip()
    assert doc.problem_texts() == ["scene #0: step 3: movement target 'far_door' isn't a [x, z] or a "
                                   "known marker/NPC name. Known: Cid, Mira, Tam, altar, player, spawn "
                                   "(define a [[marker]] or use [x, z])."]
    assert doc.problems_lbl.text() == "1 problem — click one to go to it."
    assert doc.problems_lbl.property("state") == "error"
    assert lst.height() >= widgets.wrapped_rows_height(lst), "as tall as its rows: no cut line"
    doc.rail.setCurrentRow(1)                          # another scene is showing
    assert doc._scene == 1 and doc._selected_step is None
    lst.itemClicked.emit(lst.item(0))                  # (every render refills the list: ask it again)
    assert doc._scene == 0 and doc._selected_step == 3, "the click shows the scene and selects the step"
    lst.itemClicked.emit(lst.item(0))
    assert doc._selected_step == 3, "a second click does not toggle the selection off"


def test_no_problems_is_one_plain_line_and_no_list(doc, tmp_path):
    _shown(doc, tmp_path)
    assert doc.problems_lbl.text() == CutsceneDoc.NO_PROBLEMS and doc.problems_list.isHidden()
    assert doc.problems_list.count() == 0 and doc.problem_texts() == []
    assert not doc.problems_lbl.property("state")


def test_a_pair_of_scenes_that_clash_opens_the_one_that_is_not_showing(doc, tmp_path):
    _shown(doc, tmp_path, toml=FIELD_TOML.replace("requires_scenario = 300", "requires_scenario = 100"))
    def pair():                                        # (every render refills the list: ask it again)
        lst = doc.problems_list
        return next(lst.item(i) for i in range(lst.count())
                    if lst.item(i).text().startswith("Scenes #0 and #1"))
    assert doc._scene == 0
    doc.problems_list.itemClicked.emit(pair())
    assert doc._scene == 1
    doc.problems_list.itemClicked.emit(pair())
    assert doc._scene == 0


def test_the_scene_list_marks_the_scene_that_has_a_problem(doc, tmp_path):
    _shown(doc, tmp_path)
    role = cutscenedoc.Qt.ItemDataRole.AccessibleDescriptionRole
    assert all(doc.rail.item(k).icon().isNull() for k in range(2)), "nothing wrong: no marks, no column"
    _shown(doc, tmp_path, toml=_LOST)
    bad, fine = doc.rail.item(0), doc.rail.item(1)
    assert bad.data(role) == "1 problem" and bad.toolTip().endswith("1 problem")
    assert not bad.icon().isNull() and not fine.icon().isNull(), "a fine scene keeps the column: a blank"
    assert not fine.data(role) and "problem" not in fine.toolTip()
    px = doc.rail.iconSize()
    red = bad.icon().pixmap(px).toImage()
    blank = fine.icon().pixmap(px).toImage()
    inked = lambda im: sum(im.pixelColor(x, y).alpha() > 0                      # noqa: E731
                           for x in range(im.width()) for y in range(im.height()))
    assert inked(red) > 0 and inked(blank) == 0


def test_a_walk_that_will_stall_says_so_on_its_row_without_a_rebuild(doc, tmp_path):
    """The staging check's verdict was painted on the stage (folded for most rows) and listed in
    another column. It is said on the step's row -- in place: the check lands while the author
    may be typing in the editor the ladder hosts, and a rebuild would drop that focus."""
    _shown(doc, tmp_path)
    rows = list(doc.ladder._rows)
    assert not _marks(doc, 0, "stall")
    doc._verdicts = [{"scene": 0, "step": 0, "actor": "Cid", "a": (0, 400), "b": (2000, 2000),
                      "text": _STALL}]
    doc._paint_verdicts()
    assert doc.ladder._rows == rows and all(a is b for a, b in zip(doc.ladder._rows, rows)), \
        "the rows were not rebuilt"
    mark = _marks(doc, 0, "stall")
    assert len(mark) == 1 and mark[0].toolTip() == _STALL
    assert "ends off the floor" in _row_texts(doc, 0)
    assert not _marks(doc, 1, "stall") and not _marks(doc, 2, "stall")
    role = cutscenedoc.Qt.ItemDataRole.AccessibleDescriptionRole
    assert doc.rail.item(0).data(role) == "1 walk that will stall"
    doc._on_step_select(1)                             # a rebuild (selection) keeps the verdict's mark
    assert len(_marks(doc, 0, "stall")) == 1
    doc.rail.setCurrentRow(1)                          # another scene's step 0 is a different, fine step
    assert not _marks(doc, 0, "stall")
    doc.rail.setCurrentRow(0)
    doc._verdicts = []
    doc._paint_verdicts()
    assert not _marks(doc, 0, "stall") and not doc.rail.item(0).data(role)
    assert doc.rail.item(0).icon().isNull()


def test_a_row_with_a_problem_does_not_also_say_it_stalls(doc, tmp_path):
    """One thing beside a row's mark: what is wrong with the step itself comes first."""
    _shown(doc, tmp_path, toml=_LOST)
    doc._verdicts = [{"scene": 0, "step": 3, "actor": "Cid", "a": (0, 400), "b": (2000, 2000),
                      "text": _STALL}]
    doc._paint_verdicts()
    assert _marks(doc, 3, "problem") and not _marks(doc, 3, "stall")


def test_the_stage_says_which_steps_it_did_not_draw(doc, tmp_path):
    _shown(doc, tmp_path, toml=_LOST)
    said = [words for item, words in doc.canvas._placards if item.data(0) == "unresolved"]
    assert said == ["Step 3 is not drawn: it goes to a place this room does not have"]

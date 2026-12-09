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

from PySide6.QtWidgets import QApplication, QPushButton      # noqa: E402

from ff9mapkit.editor import forms                           # noqa: E402
from ff9mapkit.editor.theme import pick_palette              # noqa: E402
from ff9mapkit.workspace import cutscenedoc, cutscenescan as cs   # noqa: E402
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
    assert names == ["Cid", "Mira", "Tam"] and doc.editor.actor.currentText() == "Cid"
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
        ed.kind.setCurrentIndex(list(forms.STEP_KIND).index(kind))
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
    ed.kind.setCurrentIndex(list(forms.STEP_KIND).index("path"))
    ed.value_line.setText("altar")
    ed.choices.activated.emit(_choice_values(ed).index("Tam") + 1)
    assert ed.value_line.text() == "altar; Tam"
    ed.kind.setCurrentIndex(list(forms.STEP_KIND).index("turn"))
    assert _choice_values(ed) == [b for b, _lab in cs.TURN_CHOICES]
    ed.choices.activated.emit(_choice_values(ed).index(192) + 1)
    assert ed.value_line.text() == "192"
    assert ed.read_step()["turn"] == 192


def test_only_place_and_turn_steps_show_the_picker(doc, tmp_path):
    _fed(doc, tmp_path)
    doc._edit_step(0)
    ed = doc.editor
    for kind in forms.STEP_KIND:
        ed.kind.setCurrentIndex(list(forms.STEP_KIND).index(kind))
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
    assert "moves someone" in doc.stage_why.fullText()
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
    doc._on_step_select(1)                             # a turn draws nothing on the stage
    assert not _open(doc)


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
    doc.editor.kind.setCurrentIndex(list(forms.STEP_KIND).index("walk"))
    assert _open(doc), "the moment it becomes a walk"
    doc.editor.kind.setCurrentIndex(list(forms.STEP_KIND).index("wait"))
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

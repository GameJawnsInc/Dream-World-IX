"""The editor's tk-free forms layer: parsers, entity<->form round-trip, and cutscene steps."""

from __future__ import annotations

import pytest

from ff9mapkit.editor import forms


# --- parsers ----------------------------------------------------------------------------
def test_parse_optint():
    assert forms.parse_optint("") is None
    assert forms.parse_optint("  42 ") == 42
    with pytest.raises(ValueError):
        forms.parse_optint("nope")


def test_parse_coord_and_pair_accept_comma_or_space():
    assert forms.parse_coord("0, -700") == [0, -700]
    assert forms.parse_coord("400 -200") == [400, -200]
    assert forms.parse_pair("232, 1") == [232, 1]
    assert forms.parse_coord("") is None
    with pytest.raises(ValueError):
        forms.parse_coord("1 2 3")


def test_parse_laterlist_reads_rows_in_story_order():
    assert forms.parse_laterlist("") is None and forms.parse_laterlist(" ; ") is None
    assert forms.parse_laterlist("bells_down, 4015; 8721, 4016, 1") == [
        {"requires_flag": "bells_down", "to": 4015}, {"requires_flag": 8721, "to": 4016, "entrance": 1}]
    assert forms.parse_laterlist("a, 1\nb, 2") == [{"requires_flag": "a", "to": 1}, {"requires_flag": "b", "to": 2}]
    for bad in ("4015", "bells_down", ", 4015", "bells_down, street", "bells_down, 4015, 1, 2"):
        with pytest.raises(ValueError, match="flag, field id"):
            forms.parse_laterlist(bad)


@pytest.mark.parametrize("text, rows", [
    ("hub", [{"to": "hub"}]), (", hub, 2", [{"to": "hub", "entrance": 2}]), ("bells_down, end", [{"requires_flag": "bells_down", "to": "end"}]),
    ("8721, hub, 3; End", [{"requires_flag": 8721, "to": "hub", "entrance": 3}, {"to": "End"}]),
    ("hub, 2", [{"requires_flag": "hub", "to": 2}]),              # a flag may be called that: the place is the second word
    ("hub, hub", [{"requires_flag": "hub", "to": "hub"}]),
])
def test_a_later_row_that_leads_home_needs_no_flag(text, rows):
    assert forms.parse_laterlist(text) == rows and forms.format_laterlist(rows) == text


@pytest.mark.parametrize("bad", [", hub, x", "a, b, hub", "worldmap", "bells_down, worldmap", "bells_down, hub, 1, 2", ", "])
def test_a_later_row_with_a_word_that_is_no_place_is_refused(bad):
    with pytest.raises(ValueError, match="flag, field id"):
        forms.parse_laterlist(bad)


def test_the_words_an_exit_takes_are_the_builds_own():
    from ff9mapkit import hometoml
    assert forms.HOME_WORDS == (hometoml.HUB, hometoml.END) and forms.GATEWAY_WORDS == forms.HOME_WORDS + (hometoml.WORLDMAP,)
    assert set(forms.EXIT_LABELS) == set(forms.GATEWAY_WORDS) == set(hometoml._PLACES)
    assert all(label.startswith(f"{w}: ") for w, label in forms.EXIT_LABELS.items())


_EXITS = [(forms.GATEWAY_SPEC, "to", forms.GATEWAY_WORDS), (forms.CUTSCENE_SPEC, "then_warp", forms.HOME_WORDS),
          (forms.CHOICE_OPTION_SPEC, "warp", forms.HOME_WORDS)]


@pytest.mark.parametrize("spec, key, words", _EXITS)
def test_an_exit_takes_a_word_in_place_of_a_field_id(spec, key, words):
    f = next(f for f in spec if f.key == key)
    assert f.choices == words and set(words) <= set(f.choice_labels) and forms.wants_id(f)
    for value in (*words, "HUB", 4201):
        values = forms.entity_to_values(spec, {key: value})
        assert values[key] == str(value) and forms.build_entity(spec, values)[key] == value
    assert forms.build_entity(spec, {key: " hub "})[key] == "hub"
    if key != "to":                                                        # a door must lead somewhere
        assert key not in forms.build_entity(spec, {key: "  "})


@pytest.mark.parametrize("spec, key, words", _EXITS)
def test_a_word_that_is_none_names_the_ones_there_are(spec, key, words):
    says = r"expected a whole number, " + ("hub, end or worldmap" if len(words) == 3 else "hub or end") + ", got 'the docks'"
    with pytest.raises(ValueError, match=says):
        forms.build_entity(spec, {key: "the docks"})
    if key != "to":
        with pytest.raises(ValueError, match=", got 'worldmap'"):           # only a door leads there with the bare word
            forms.build_entity(spec, {key: "worldmap"})


def test_the_other_number_boxes_take_a_number_and_no_word():
    with pytest.raises(ValueError, match="^Entrance: expected a whole number, got 'hub'$"):
        forms.build_entity(forms.GATEWAY_SPEC, {"to": "hub", "entrance": "hub"})
    with pytest.raises(ValueError, match="^To field id: a whole number, hub, end or worldmap is required$"):
        forms.build_entity(forms.GATEWAY_SPEC, {"to": ""})


def test_a_row_of_a_menu_says_where_it_leads():
    said = lambda **o: forms.option_summary({"text": "Go", **o})                          # noqa: E731
    assert said() == "Go" and said(warp=4201) == "Go  [to field 4201]" and said(warp="hub", gil=-5) == "Go  [-5g, to the hub]"
    assert said(warp="end") == "Go  [to the hub, with the story finished]"
    assert said(worldmap={"arrive": [0, 0]}) == "Go  [to the world map]" and said(journey="town") == "Go  [the story 'town']"
    assert forms.option_summary({"journey": "town"}) == "the story 'town'" and forms.option_summary({}) == "(no text)"
    assert [forms.option_leads(o) for o in ({}, {"warp": 5}, {"worldmap": {}})] == [None, 5, "worldmap"]


def test_browse_does_not_search_for_a_word_in_place_of_an_id():
    assert forms.pick_query(forms.OPTINT, " Hub", forms.HOME_WORDS) == "" and forms.pick_query(forms.OPTINT, "hub") == "hub"
    assert forms.pick_query(forms.OPTINT, "Dali", forms.HOME_WORDS) == "Dali"


def test_a_later_row_the_form_cannot_show_is_named_not_dropped():
    """A hand-typed row without its `to`: opening the form says which field holds what. It must not come up blank,
    or the next save would delete the row."""
    with pytest.raises(ValueError, match="Later leads to: the file holds"):
        forms.entity_to_values(forms.GATEWAY_SPEC, {"to": 1, "later": [{"requires_flag": "bells_down"}]})


def test_parse_zone_requires_4_or_5_points():
    z = forms.parse_zone("-700 -2400; 700 -2400; 700 -1900; -700 -1900")
    assert z == [[-700, -2400], [700, -2400], [700, -1900], [-700, -1900]]
    assert forms.parse_zone("") is None
    with pytest.raises(ValueError):
        forms.parse_zone("0 0; 1 1; 2 2")            # only 3 points


# --- entity <-> form values round-trip ---------------------------------------------------
@pytest.mark.parametrize("spec,entity", [
    (forms.NPC_SPEC, {"name": "Vivi", "preset": "vivi", "pos": [0, -700], "dialogue": "hi",
                      "requires_flag": 200}),
    # the ANIMSET kind: a DICT value through a text widget (str() wrote "{'stand': 560}" and the parser
    # then refused its own output). Slot order is the canonical one, so the line is stable across saves.
    (forms.NPC_SPEC, {"name": "Inn", "model": "GEO_NPC_F0_BAR",
                      "anims": {"stand": 560, "walk": 571, "run": 571, "left": 560, "right": 560}}),
    (forms.NPC_SPEC, {"name": "Inn", "model": 8, "anims": {"stand": 148}}),   # a partial set round-trips
    (forms.GATEWAY_SPEC, {"name": "door", "to": 4000, "entrance": 0,
                          "zone": [[-1100, -2400], [1100, -2400], [1100, -1750], [-1100, -1750]]}),
    (forms.GATEWAY_SPEC, {"name": "street", "to": 4002, "entrance": 2,        # a row with an entrance, one without
                          "later": [{"requires_flag": "bells_down", "to": 4015},
                                    {"requires_flag": 8721, "to": 4016, "entrance": 0}]}),
    (forms.CUTSCENE_SPEC, {"then_warp": 4015, "then_entrance": 0}),
    (forms.EVENT_SPEC, {"name": "chest", "message": "got it", "give_item": [232, 1], "gil": 1000,
                        "set_flag": [200, 1], "once": False,
                        "zone": [[-700, -2400], [700, -2400], [700, -1900], [-700, -1900]]}),
    (forms.ENCOUNTER_SPEC, {"scene": 67, "freq": 200, "battle_music": 0}),
    (forms.ENCOUNTER_SPEC, {}),                                     # no encounter -> empty section (no soft-lock)
    (forms.MUSIC_SPEC, {"song": 9}),
    (forms.MUSIC_SPEC, {}),                                         # no field music -> empty section (no soft-lock)
    (forms.PARTY_SPEC, {"add": ["Steiner", "Beatrix"], "remove": ["Eiko"]}),
    (forms.PARTY_SPEC, {"add": ["vivi", 3]}),                       # mixed name + CharacterOldIndex round-trips
    (forms.STARTUP_SPEC, {"scenario": 2600,
                          "flags": [{"flag": "boss_dead", "value": 1}, {"flag": 8001, "value": 0}]}),
    (forms.STARTUP_SPEC, {"scenario": "dali",                       # area name + the advanced word/byte levers
                          "words": [{"byte": 236, "value": 65280}], "bytes": [{"byte": 361, "value": 4}]}),
    (forms.FIELD_SPEC, {"id": 4003, "name": "ROOM", "area": 11, "text_block": 1073}),
    (forms.FIELD_SPEC, {"id": 4003, "name": "ROOM", "area": 11, "text_block": 1073,
                        "location": "Mog's Hut"}),      # the menu LOCATION title round-trips through the form
    (forms.CHOICE_SPEC, {"npc": "Vivi", "prompt": "What'll it be?", "tail": "UPR"}),
    (forms.CHOICE_SPEC, {"zone": [[300, -400], [700, -400], [700, -800], [300, -800]],
                         "prompt": "Pull the lever?", "once": False}),
    (forms.CHOICE_OPTION_SPEC, {"text": "Yes", "reply": "ok", "give_item": ["Potion", 1],
                                "gil": -100, "set_flag": [8001, 1]}),
])
def test_entity_form_roundtrip(spec, entity):
    assert forms.build_entity(spec, forms.entity_to_values(spec, entity)) == entity


def test_empty_optionals_are_omitted():
    e = forms.build_entity(forms.NPC_SPEC, {"name": "A", "preset": "", "dialogue": "", "pos": "",
                                            "model": "", "animset": "", "requires_flag": ""})
    assert e == {"name": "A"}                          # only the set field survives


def test_empty_optional_single_forms_do_not_raise():
    # regression: the Music/Encounter forms' key field is OPTINT, so opening one on a field that has none
    # and leaving (or saving) yields an EMPTY entity -- it must NOT raise (a blank required INT did,
    # soft-locking the form on "fix it before leaving this form"). An empty section is then skipped by the
    # commit/save paths (and the build skips an [encounter]/[music] with no scene/song).
    assert forms.build_entity(forms.MUSIC_SPEC, {"song": ""}) == {}
    assert forms.build_entity(forms.ENCOUNTER_SPEC, {"scene": "", "freq": "", "battle_music": ""}) == {}


def test_blank_required_int_errors():
    # INT is the REQUIRED int kind: a blank one is an error (not a silent drop), so a missing slot / ai_phase
    # then/else can't reach disk as an omitted key. OPTINT stays optional.
    spec = [forms.Field("id", "Field ID", forms.INT), forms.Field("note", "Note", forms.STR),
            forms.Field("extra", "Extra", forms.OPTINT)]
    with pytest.raises(ValueError):
        forms.build_entity(spec, {"id": "", "note": "hi", "extra": ""})
    assert forms.build_entity(spec, {"id": "5", "note": "", "extra": ""}) == {"id": 5}   # provided -> fine


def test_once_bool_omitted_when_default_true():
    # once defaults to True -> omitted; once=False -> written
    on = forms.build_entity(forms.EVENT_SPEC, {"name": "e", "message": "m", "once": True})
    off = forms.build_entity(forms.EVENT_SPEC, {"name": "e", "message": "m", "once": False})
    assert "once" not in on and off["once"] is False


# --- cutscene steps ---------------------------------------------------------------------
def test_make_step_and_summary():
    assert forms.make_step("say", "hello") == {"say": "hello"}
    assert forms.make_step("wait", "30") == {"wait": 30}
    assert forms.make_step("walk", "0, -800") == {"walk": [0, -800]}
    assert forms.make_step("face_player", "") == {"face_player": True}
    assert forms.make_step("set_flag", "201, 1") == {"set_flag": [201, 1]}
    assert forms.step_summary({"walk": [0, -800]}) == "walk: 0, -800"
    assert forms.step_summary({"face_player": True}) == "face_player"
    with pytest.raises(ValueError):
        forms.make_step("wait", "")                   # needs a value


def test_step_value_text_roundtrip():
    for step in ({"say": "hi"}, {"wait": 30}, {"walk": [1, 2]}, {"set_flag": [200, 1]},
                 {"animation": 7302}, {"face_player": True}):
        k = forms.step_key(step)
        assert forms.make_step(k, forms.step_value_text(step)) == step


# --- movement steps: names, coords, routes, gestures (script-builder coverage) -------------
def test_parse_point_accepts_coords_or_a_name():
    assert forms.parse_point("0, -800") == [0, -800]
    assert forms.parse_point("400 -200") == [400, -200]
    assert forms.parse_point("fountain") == "fountain"     # a marker name
    assert forms.parse_point("@player") == "@player"       # an entity ref
    with pytest.raises(ValueError):
        forms.parse_point("")


def test_parse_path_mixes_names_and_coords():
    assert forms.parse_path("door; fountain; @player") == ["door", "fountain", "@player"]
    assert forms.parse_path("0 0; 100 200") == [[0, 0], [100, 200]]
    with pytest.raises(ValueError):
        forms.parse_path("   ")


def test_parse_anim_id_or_name():
    assert forms.parse_anim("7302") == 7302
    assert forms.parse_anim("glad") == "glad"
    with pytest.raises(ValueError):
        forms.parse_anim("")


def test_make_step_covers_all_kinds():
    assert forms.make_step("walk", "fountain") == {"walk": "fountain"}
    assert forms.make_step("walk", "0, -800") == {"walk": [0, -800]}
    assert forms.make_step("path", "a; b") == {"path": ["a", "b"]}
    assert forms.make_step("teleport", "@player") == {"teleport": "@player"}
    assert forms.make_step("animation", "glad") == {"animation": "glad"}
    assert forms.make_step("animation", "7302") == {"animation": 7302}
    assert forms.make_step("face_player", "") == {"face_player": True}


def test_step_value_text_round_trips_new_kinds():
    for step in ({"walk": "fountain"}, {"walk": [0, -800]}, {"path": ["a", [1, 2]]},
                 {"animation": "glad"}, {"animation": 7302}, {"teleport": "@player"}):
        k = forms.step_key(step)
        assert forms.make_step(k, forms.step_value_text(step)) == step
    assert "fountain" in forms.step_summary({"walk": "fountain"})


def test_step_help_covers_every_step_type():
    assert set(forms.STEP_HELP) == set(forms.STEP_KIND)


# --- choices (give_item by name/id, option summaries) ------------------------------------
def test_parse_itemcount_name_or_id():
    assert forms.parse_itemcount("Potion, 1") == ["Potion", 1]
    assert forms.parse_itemcount("236") == [236, 1]
    assert forms.parse_itemcount("236, 2") == [236, 2]
    assert forms.parse_itemcount("Phoenix Down, 3") == ["Phoenix Down", 3]   # name may contain spaces
    assert forms.parse_itemcount("") is None
    with pytest.raises(ValueError):
        forms.parse_itemcount(", 2")                  # no item


def test_choice_and_option_summaries():
    ch = {"npc": "Vivi", "prompt": "What'll it be?", "options": [{"text": "Yes"}, {"text": "No"}]}
    s = forms.choice_summary(ch)
    assert "Vivi" in s and "(2)" in s
    o = {"text": "Buy", "reply": "ok", "give_item": ["Potion", 1], "gil": -100, "set_flag": [8001, 1]}
    summ = forms.option_summary(o)
    assert all(t in summ for t in ("Buy", "reply", "item", "-100g", "8001"))


def test_marker_and_dialogue_specs_round_trip():
    m = {"name": "spot", "pos": [10, -20]}
    assert forms.build_entity(forms.MARKER_SPEC, forms.entity_to_values(forms.MARKER_SPEC, m)) == m
    d = {"wrap": 0}
    assert forms.build_entity(forms.DIALOGUE_SPEC, forms.entity_to_values(forms.DIALOGUE_SPEC, d)) == d


def test_dialogue_preserves_interior_newlines_through_build_and_toml():
    # Multi-line dialogue: an interior \n is FF9's native in-window line break. build_entity must keep it
    # (it strips only leading/trailing whitespace, never interior breaks), and the doc's TOML serializer
    # must round-trip it losslessly -- so a line authored in the multi-line widget survives to the .mes.
    import tomllib

    from ff9mapkit.editor import model
    e = forms.build_entity(forms.NPC_SPEC, {"name": "Vivi", "dialogue": "Line one\nLine two\nLine three"})
    assert e["dialogue"] == "Line one\nLine two\nLine three"          # interior \n preserved by build_entity
    back = tomllib.loads(model.dumps({"npc": [e]}))
    assert back["npc"][0]["dialogue"] == "Line one\nLine two\nLine three"   # and by the TOML write+read
    # edges ARE trimmed (a stray leading space / trailing blank line is dropped); interior is untouched
    assert forms.build_entity(forms.NPC_SPEC, {"name": "V", "dialogue": "  A\nB  \n"})["dialogue"] == "A\nB"
    # the same holds for the other on-screen-text fields (message / prompt / reply)
    assert forms.build_entity(forms.EVENT_SPEC, {"name": "e", "message": "a\nb"})["message"] == "a\nb"
    assert forms.build_entity(forms.CHOICE_OPTION_SPEC, {"text": "x", "reply": "a\nb"})["reply"] == "a\nb"


def test_section_help_present_for_all_sections():
    for key in ("field", "camera", "dialogue", "encounter", "music", "cutscene",
                "npc", "gateway", "event", "marker", "journey_menu"):
        assert forms.SECTION_HELP.get(key)


def test_a_hubs_menu_round_trips():
    """The keys of [journey_menu] that say who opens it and what it says. The rest of a [[choice]]'s keys stay in the file."""
    menu = {"npc": "keeper", "prompt": "Where to,\nkupo?", "stay": "Stay here.", "journeys": ["sky", "village"]}
    vals = forms.entity_to_values(forms.JOURNEY_MENU_SPEC, menu)
    assert vals["journeys"] == "sky, village"
    assert forms.build_entity(forms.JOURNEY_MENU_SPEC, vals) == menu
    assert forms.build_entity(forms.JOURNEY_MENU_SPEC, {**vals, "prompt": " ", "stay": "", "journeys": ""}) == {"npc": "keeper"}


# ---- F2: name-tolerant story-flag fields (FLAGREF / FLAGPAIR) ----------------------------
def test_parse_flagref_accepts_name_or_index():
    assert forms.parse_flagref("") is None
    assert forms.parse_flagref(" 8512 ") == 8512
    assert forms.parse_flagref("boss_dead") == "boss_dead"      # a NAME passes through (resolved at build)


def test_parse_flagpair_accepts_name_or_index():
    assert forms.parse_flagpair("") is None
    assert forms.parse_flagpair("8512, 1") == [8512, 1]
    assert forms.parse_flagpair("boss_dead") == ["boss_dead", 1]    # value defaults to 1
    assert forms.parse_flagpair("boss_dead, 0") == ["boss_dead", 0]


def test_flag_fields_roundtrip_names_and_advertise_catalog():
    e = forms.build_entity(forms.EVENT_SPEC,
                           {"name": "chest", "requires_flag": "gate", "set_flag": "gate, 1"})
    assert e["requires_flag"] == "gate" and e["set_flag"] == ["gate", 1]
    vals = forms.entity_to_values(forms.EVENT_SPEC, e)
    assert vals["requires_flag"] == "gate" and vals["set_flag"] == "gate, 1"
    rf = next(f for f in forms.NPC_SPEC if f.key == "requires_flag")
    assert rf.kind == forms.FLAGREF and rf.catalog == "flag"        # editor renders a Browse picker
    sf = next(f for f in forms.EVENT_SPEC if f.key == "set_flag")
    assert sf.kind == forms.FLAGPAIR


def test_flagref_index_still_roundtrips():
    e = forms.build_entity(forms.NPC_SPEC, {"name": "v", "requires_flag": "8700"})
    assert e["requires_flag"] == 8700                              # a numeric index stays an int


# ---- [party]: STRLIST (comma/space-separated member names or indices) --------------------
def test_parse_strlist_names_indices_and_empty():
    assert forms.parse_strlist("") is None
    assert forms.parse_strlist("   ") is None
    assert forms.parse_strlist("Steiner, Beatrix") == ["Steiner", "Beatrix"]
    assert forms.parse_strlist("vivi steiner") == ["vivi", "steiner"]   # whitespace-separated too
    assert forms.parse_strlist("vivi, 3") == ["vivi", 3]                # a numeric token -> int


def test_parse_optfloat_number_and_empty():
    assert forms.parse_optfloat("") is None
    assert forms.parse_optfloat("   ") is None
    assert forms.parse_optfloat("1.5") == 1.5
    assert forms.parse_optfloat("-30") == -30.0
    with pytest.raises(ValueError):
        forms.parse_optfloat("abc")


def test_format_strlist_handles_a_scalar_without_crashing():
    # a hand-authored TOML may give a STRLIST key a scalar (a bare name, or a raw-int escape hatch like a
    # scene/enemy `flags = 9`) -- format it as-is, never iterate it into chars / TypeError on an int.
    assert forms.format_strlist(["a", "b"]) == "a, b"
    assert forms.format_strlist(9) == "9"                               # raw int -> "9" (no TypeError)
    assert forms.format_strlist("Steiner") == "Steiner"                 # bare string -> itself (not "S, t, e…")


def test_party_spec_builds_party_table_and_omits_empty():
    e = forms.build_entity(forms.PARTY_SPEC, {"add": "Steiner, Beatrix", "remove": ""})
    assert e == {"add": ["Steiner", "Beatrix"]}                    # empty remove omitted; add is a real list


def test_encounter_scene_advertises_the_battle_scene_catalog():
    # the scene field is CATINT -- blank = no encounter (so opening the form on a battle-less field doesn't
    # soft-lock), a number is an id, and a battle-scene NAME stays a name (build.resolve_encounter_scenes
    # resolves it). It advertises the battle-scene catalog so the editor renders a Browse picker, pointing at
    # the rich install-backed 'encounter' kind FIRST (real monster/place labels when the battle index is warm)
    # with the baked install-free 'scene' kind as the never-empty fallback.
    scene = next(f for f in forms.ENCOUNTER_SPEC if f.key == "scene")
    assert scene.kind == forms.CATINT and scene.catalog == "encounter,scene"
    # ...and Browse still fills the ID: a warm 'encounter' LABEL ("Goblin, Fang -- Evil Forest (field 250,
    # random)") is not a value any resolver takes, so the picker can only safely hand back the number.
    assert forms.wants_id(scene), "the battle-scene picker must keep answering with the id"


def test_a_typed_battle_scene_name_saves_as_a_name():
    # THE REGRESSION: commit 04b1e3e4 made `scene = "BSC_CA_E013"` legal TOML that builds, but the form's
    # OPTINT parser refused it at Save with "expected a whole number" -- the editor was stricter than the
    # format it edits, while its own placeholder invited the name.
    assert forms.build_entity(forms.ENCOUNTER_SPEC, {"scene": "BSC_CA_E013"}) == {"scene": "BSC_CA_E013"}
    assert forms.build_entity(forms.ENCOUNTER_SPEC, {"scene": "67"}) == {"scene": 67}   # an id stays an id
    assert forms.build_entity(forms.ENCOUNTER_SPEC, {"scene": ""}) == {}                # blank = no battles
    # round-trip: a name survives the form both ways, so re-opening and saving cannot rewrite the author's file
    e = {"scene": "BSC_CA_E013", "freq": 64}
    assert forms.build_entity(forms.ENCOUNTER_SPEC, forms.entity_to_values(forms.ENCOUNTER_SPEC, e)) == e


def test_npc_model_takes_a_geo_name_like_the_build_does():
    # the same defect, same spec file: build.resolve_npc_model has always taken an exact GEO name (and the
    # Inspector's _node_problems validates a typed one), but the form's OPTINT refused it.
    model = next(f for f in forms.NPC_SPEC if f.key == "model")
    assert model.kind == forms.CATINT and forms.wants_id(model)
    assert forms.build_entity(forms.NPC_SPEC, {"name": "n", "model": "GEO_NPC_F0_BAR"}) == {
        "name": "n", "model": "GEO_NPC_F0_BAR"}
    assert forms.build_entity(forms.NPC_SPEC, {"name": "n", "model": "8"}) == {"name": "n", "model": 8}


def test_a_placeholder_never_promises_a_name_the_parser_refuses():
    """THE CALL-SITE LAW, on a sentence: forms_qt promised "a {catalog} name or id" for EVERY catalog field,
    including the numeric ones whose parser rejected every name. The promise now tracks the parser."""
    scene = next(f for f in forms.ENCOUNTER_SPEC if f.key == "scene")
    song = next(f for f in forms.MUSIC_SPEC if f.key == "song")
    npc_model = next(f for f in forms.NPC_SPEC if f.key == "model")
    flag = next(f for f in forms.EVENT_SPEC if f.key == "requires_flag")
    assert forms.placeholder_for(song) == "a song id", "song is int-only at build -- don't offer a name"
    assert "name" in forms.placeholder_for(npc_model), "a GEO name is legal here"
    assert "BSC_" in forms.placeholder_for(scene), "the explicit override names the TYPEABLE kind"
    assert forms.placeholder_for(flag) == "a flag name or id"
    assert forms.placeholder_for(next(f for f in forms.EVENT_SPEC if f.key == "gil")) == "", "no catalog"
    # every catalog field's promise must match what its own parser accepts -- no exceptions to hand-audit
    for spec in (forms.FIELD_SPEC, forms.NPC_SPEC, forms.GATEWAY_SPEC, forms.EVENT_SPEC, forms.CHEST_SPEC,
                 forms.PROP_SPEC, forms.SPS_SPEC, forms.ENCOUNTER_SPEC, forms.MUSIC_SPEC, forms.PLAYER_SPEC):
        for f in spec:
            if not f.catalog:
                continue
            offers_name = "name" in forms.placeholder_for(f)
            try:
                forms.build_entity(spec, {**{g.key: "" for g in spec}, f.key: "SomeCatalogName",
                                          **{g.key: "0" for g in spec if g.kind == forms.INT}})
                parses_name = True
            except ValueError:
                parses_name = False
            assert offers_name == parses_name, \
                f"{f.key}: the placeholder offers name={offers_name} but the parser accepts {parses_name}"


# ---- ANIMSET: the five movement slots as one text field -----------------------------------
def test_parse_animset_slots_and_ids():
    assert forms.parse_animset("") is None
    assert forms.parse_animset("stand=560, walk=571") == {"stand": 560, "walk": 571}
    assert forms.parse_animset(" STAND = 560 ; run:571 ") == {"stand": 560, "run": 571}   # both separators
    assert forms.format_animset({"walk": 571, "stand": 560}) == "stand=560, walk=571", \
        "the canonical slot order, so re-saving an unedited form cannot reorder the author's line"


def test_parse_animset_refuses_a_bad_slot_or_a_gesture_name():
    """The .eb anim setters are u16 and content.npc._anim16 int()s the value, so a NAME here would die
    mid-build with no field named; and an unknown slot would be silently dropped by _complete_anims
    (it back-fills from `stand`) -- the NPC would ship the wrong clip with no error anywhere."""
    for bad in ("stand=idle", "stnad=560", "560", "stand"):
        with pytest.raises(ValueError):
            forms.parse_animset(bad)


def test_the_animset_field_is_wired_into_the_npc_spec():
    """THE CALL-SITE LAW: a kind nothing spends is a kind that does not exist."""
    f = next(f for f in forms.NPC_SPEC if f.key == "anims")
    assert f.kind == forms.ANIMSET and f.catalog == "animset" and f.advanced
    assert not forms.wants_id(f), "the animset picker writes a whole LINE, not one id"
    assert f.placeholder and "name" not in f.placeholder, \
        "placeholder_for's default would promise a NAME this parser refuses (the audit below)"


def test_the_workspace_only_catalogs_grow_no_dead_tk_button():
    """The tk editor's picker indexes the Info Hub; the animation kinds are a Workspace dialog. A
    Browse the picker cannot answer is a dead control (six shipped that way in round 6)."""
    anims = next(f for f in forms.NPC_SPEC if f.key == "anims")
    pose = next(f for f in forms.PROP_SPEC if f.key == "pose")
    model = next(f for f in forms.NPC_SPEC if f.key == "model")
    assert not forms.tk_browsable(anims) and not forms.tk_browsable(pose)
    assert forms.tk_browsable(model), "the Info Hub kinds keep their tk Browse"
    assert pose.catalog == "anim", "the prop pose reaches the gesture picker (own-form-first at build)"


# ---- [startup]: scenario beat + list-of-table flag/word/byte writes -----------------------
def test_parse_flagdictlist_rows_names_and_indices():
    assert forms.parse_flagdictlist("") is None
    assert forms.parse_flagdictlist("boss_dead, 1; 8001, 0") == [
        {"flag": "boss_dead", "value": 1}, {"flag": 8001, "value": 0}]
    assert forms.parse_flagdictlist("gate") == [{"flag": "gate", "value": 1}]   # bare name -> value 1


def test_parse_bytedictlist_rows_need_byte_and_value():
    assert forms.parse_bytedictlist("") is None
    assert forms.parse_bytedictlist("236, 65280; 361, 4") == [
        {"byte": 236, "value": 65280}, {"byte": 361, "value": 4}]
    with pytest.raises(ValueError):
        forms.parse_bytedictlist("236")                  # a row needs both byte AND value


def test_startup_spec_omits_empty_and_keeps_scenario_zero():
    # an all-empty startup form writes nothing (a no-op [startup]); scenario 0 is a real beat, not "empty"
    assert forms.build_entity(forms.STARTUP_SPEC, {"scenario": "", "flags": "", "words": "", "bytes": ""}) == {}
    assert forms.build_entity(forms.STARTUP_SPEC, {"scenario": "0"}) == {"scenario": 0}

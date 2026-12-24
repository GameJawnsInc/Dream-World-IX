"""``editor.fieldrefs`` -- what one field's rows say about each other, and where they stand.

The Inspector draws its links and its room map from these two readings, so they are fenced on their own,
without Qt: every tie is read from BOTH ends, a name that matches nothing is not a tie (never an error),
and a hand-edited file of any shape reads as "nothing" rather than raising.
"""
from __future__ import annotations

import pytest

from ff9mapkit.editor import fieldrefs as fr

DATA = {
    "walkmesh": {"quad": [[-1400, -2400], [1400, -2400], [1400, -800], [-1400, -800]]},
    "player": {"spawn": [0, -2000], "face": 128,
               "arrival": [{"entrance": 2, "pos": [900, -1000], "face": 64}]},
    "flag": [{"name": "boss_dead", "index": 8720}, {"name": "spare", "index": 8721},
             {"name": "lonely", "index": 8722}],
    "npc": [{"name": "Vivi", "preset": "vivi", "pos": [120, -1400], "face": 0, "requires_flag": "boss_dead"},
            {"name": "Guard", "preset": "soldier", "pos": [-600, -1200], "requires_flag_clear": 8720},
            {"name": "Far", "preset": "vivi", "requires_flag": "declared_elsewhere"}],
    "prop": [{"name": "Staff", "prop": "barrel", "attach_to": "Vivi"},
             {"prop": "barrel", "pos": [700, -1700]}],
    "gateway": [{"name": "door", "to": 4005, "entrance": 1,
                 "zone": [[-200, -2400], [200, -2400], [200, -2250], [-200, -2250], [-200, -2250]]}],
    "event": [{"name": "lever", "message": "Click.", "set_flag": ["boss_dead", 1],
               "zone": [[900, -900], [1200, -900], [1200, -1100], [900, -1100]]}],
    "chest": [{"pos": [-1000, -1900], "item": ["Potion", 1], "flag": "spare"}],
    "marker": [{"name": "stage", "pos": [0, -1000]}],
    "choice": [{"npc": "Vivi", "prompt": "Buy?",
                "options": [{"text": "Yes", "set_flag": ["spare", 1]}, {"text": "No"}]}],
    "cutscene": {"actors": ["Vivi"], "requires_flag": "boss_dead",
                 "steps": [{"actor": "Vivi", "walk": "stage"}, {"say": "hi"}, {"teleport": "100, -200"}]},
    "startup": {"flags": [{"flag": "boss_dead", "value": 1}]},
}


def _ties(key, data=DATA):
    return {(r.verb, r.key) for r in fr.connections(data, key)}


# ------------------------------------------------------------------------------------- names
def test_a_row_is_called_one_thing():
    assert fr.row_label("npc", 0, {"name": "Sage"}) == "Sage"
    assert fr.row_label("npc", 3, {}) == "#3"
    assert fr.row_label("npc", 1, "not-a-table") == "#1"
    assert fr.row_label("prop", 0, {"prop": "barrel"}) == "barrel"
    assert fr.row_label("chest", 0, {"item": ["Potion", 1]}) == "Potion x1"
    assert fr.row_label("sps", 0, {"template": "fire", "id": 5000}) == "fire (5000)"


@pytest.mark.parametrize("ref, want", [("boss_dead", 0), (8720, 0), ("8720", 0), ("spare", 1),
                                       ("nope", None), (9999, None), (None, None), (True, None), ("", None)])
def test_a_flag_reference_finds_its_row_by_name_or_by_bit(ref, want):
    assert fr.flag_row(DATA, ref) == want


def test_split_key():
    assert fr.split_key("npc:2") == ("npc", 2)
    assert fr.split_key("cutscene") == ("cutscene", None)
    assert fr.split_key("") == ("", None)


# ------------------------------------------------------------------------------------- ties
def test_every_tie_reads_from_both_ends():
    """The point of the links: from the NPC you reach the choice, and from the choice the NPC."""
    assert ("opens the choice", "choice:0") in _ties("npc:0")
    assert ("asked by talking to", "npc:0") in _ties("choice:0")
    assert ("holds", "prop:0") in _ties("npc:0")
    assert ("held by", "npc:0") in _ties("prop:0")
    assert ("in the cast of", "cutscene") in _ties("npc:0")
    assert ("cast", "npc:0") in _ties("cutscene")
    assert ("moves someone to", "marker:0") in _ties("cutscene")
    assert ("a step moves someone here in", "cutscene") in _ties("marker:0")


def test_a_flag_lists_everything_that_sets_or_reads_it():
    ties = _ties("flag:0")
    assert ties == {("when set, shows", "npc:0"), ("when set, hides", "npc:1"), ("set by", "event:0"),
                    ("when set, plays", "cutscene"), ("set on arrival by", "startup")}
    assert _ties("flag:1") == {("remembers the opening of", "chest:0"), ("set by an option of", "choice:0")}
    assert _ties("flag:2") == set(), "a flag nothing uses has no ties"


def test_a_flag_user_points_back_at_the_flag():
    assert ("appears when set", "flag:0") in _ties("npc:0")
    assert ("appears when clear", "flag:0") in _ties("npc:1")          # by its save bit, not its name
    assert ("sets", "flag:0") in _ties("event:0")
    assert ("remembers it was opened in", "flag:1") in _ties("chest:0")
    assert ("sets on arrival", "flag:0") in _ties("startup")


def test_a_doors_later_row_is_tied_to_its_flag():
    data = {"flag": [{"name": "bells_down", "index": 8720}],
            "gateway": [{"name": "street", "to": 1, "later": [{"requires_flag": 8720, "to": 2}]}]}
    assert _ties("gateway:0", data) == {("leads elsewhere when set", "flag:0")}
    assert _ties("flag:0", data) == {("when set, turns", "gateway:0")}
    assert [r.note for r in fr.connections(data, "gateway:0")] == ["later #0"]


@pytest.mark.parametrize("wrap, note", [(lambda m: m, ""), (lambda m: [m], ""), (lambda m: [{"zone": []}, m], "menu #1")])
def test_a_hubs_menu_is_tied_to_who_opens_it(wrap, note):
    data = {"flag": [{"name": "woken", "index": 8720}], "npc": [{"name": "Mog"}],
            "journey_menu": wrap({"npc": "Mog", "requires_flag": "woken"})}
    assert _ties("journey_menu", data) == {("asked by talking to", "npc:0"), ("is offered when set", "flag:0")}
    assert _ties("npc:0", data) == {("opens", "journey_menu")} and _ties("flag:0", data) == {("when set, offers", "journey_menu")}
    assert {r.note for r in fr.connections(data, "npc:0")} == {note}


def test_a_name_that_matches_nothing_is_not_a_tie():
    """A campaign can declare the flag in another file. Not a link -- and not a complaint."""
    assert _ties("npc:2") == set()
    assert _ties("gateway:0") == set()


def test_coordinates_are_not_mistaken_for_a_marker_name():
    """``teleport = "100, -200"`` is a place, not the name of a row."""
    assert [k for (verb, k) in _ties("cutscene") if verb == "moves someone to"] == ["marker:0"]


def test_an_option_tie_says_which_option():
    r = next(r for r in fr.connections(DATA, "choice:0") if r.key == "flag:1")
    assert r.note == "option 1" and r.label == "spare"


def test_a_dispatch_says_which_scene():
    data = {"flag": [{"name": "f", "index": 8720}],
            "cutscene": [{"steps": []}, {"requires_flag": "f", "steps": []}]}
    (r,) = fr.connections(data, "cutscene")
    assert (r.verb, r.key, r.note) == ("plays when set", "flag:0", "scene #1")


def test_the_same_tie_is_listed_once():
    data = {"marker": [{"name": "m"}],
            "cutscene": {"steps": [{"walk": "m"}, {"walk": "@m"}, {"path": ["m", [0, 0], "m"]}]}}
    assert len(fr.connections(data, "cutscene")) == 1


def test_a_link_carries_the_name_the_tree_shows():
    r = next(r for r in fr.connections(DATA, "npc:0") if r.key == "choice:0")
    assert r.label == fr.row_label("choice", 0, DATA["choice"][0])
    assert next(r for r in fr.connections(DATA, "npc:0") if r.key == "cutscene").label == "", \
        "a single section's words belong to the shell"


@pytest.mark.parametrize("data", [
    None, [], "x", {"npc": "x"}, {"npc": ["x", 3, None]}, {"choice": [{"options": "x"}]},
    {"choice": [{"options": ["x", {"set_flag": "oops"}]}]}, {"cutscene": "x"}, {"cutscene": [3, "x"]},
    {"cutscene": {"steps": ["x", {"path": "x"}, {"set_flag": []}], "actors": "bob", "set_flags": "x"}},
    {"startup": "x"}, {"startup": {"flags": ["x"]}}, {"flag": "x"}, {"flag": [{"index": "abc"}]},
    {"prop": [{"attach_to": 5}]}, {"player": "x"}, {"gateway": [{"zone": "x"}]}, {"npc": [{"pos": ["a", "b"]}]},
    {"journey_menu": "x"}, {"journey_menu": [3, "x"]}, {"journey_menu": {"npc": 5, "zone": "x", "requires_flag": []}},
])
def test_a_hand_edited_file_never_raises(data):
    for key in ("npc:0", "choice:0", "cutscene", "flag:0", "startup", "nonsense", ""):
        assert fr.connections(data, key) == []
    assert isinstance(fr.sketch(data), list)


# ------------------------------------------------------------------------------------- the floor
def test_everything_with_a_place_is_on_the_map():
    marks = fr.sketch(DATA)
    by = {(m.key, m.kind) for m in marks}
    assert by == {("gateway:0", "gateway"), ("event:0", "event"), ("player", "arrival"), ("player", "spawn"),
                  ("npc:0", "npc"), ("npc:1", "npc"), ("prop:1", "prop"), ("chest:0", "chest"),
                  ("marker:0", "marker")}
    assert ("prop:0", "prop") not in by, "a held prop has no place of its own"
    assert ("npc:2", "npc") not in by, "an unplaced NPC is not drawn at the origin"


def test_a_hubs_menu_in_a_zone_is_on_the_map():
    zone = [[0, 0], [100, 0], [100, 100], [0, 100]]
    (m,) = fr.sketch({"journey_menu": {"zone": zone, "trigger": "walk"}})
    assert (m.key, m.kind, m.label, len(m.poly)) == ("journey_menu", "choice", "journey menu", 4)
    assert fr.sketch({"journey_menu": {"npc": "Mog"}}) == []


def test_zones_come_before_the_things_that_stand_on_them():
    marks = fr.sketch(DATA)
    last_zone = max(i for i, m in enumerate(marks) if m.poly)
    first_point = min(i for i, m in enumerate(marks) if m.xz is not None)
    assert last_zone < first_point


def test_a_stored_quads_doubled_corner_is_dropped():
    gate = next(m for m in fr.sketch(DATA) if m.key == "gateway:0")
    assert len(gate.poly) == 4


def test_the_blender_scene_wins_where_the_build_lets_it():
    scene = {("npc", "Vivi"): [999, -999], ("player", None): {"spawn": [5, 6]},
             ("gateway", "door"): [[0, 0], [10, 0], [10, 10], [0, 10]]}
    marks = {(m.key, m.kind): m for m in fr.sketch(DATA, scene)}
    assert marks[("npc:0", "npc")].xz == (999.0, -999.0)
    assert marks[("player", "spawn")].xz == (5.0, 6.0)
    assert marks[("gateway:0", "gateway")].poly[2] == (10.0, 10.0)
    assert marks[("npc:1", "npc")].xz == (-600.0, -1200.0), "a row the scene does not place keeps its own"


def test_marks_carry_their_facing():
    marks = {(m.key, m.kind): m for m in fr.sketch(DATA)}
    assert marks[("npc:0", "npc")].face == 0 and marks[("npc:1", "npc")].face is None
    assert marks[("player", "spawn")].face == 128 and marks[("player", "arrival")].face == 64


def test_bounds_cover_marks_and_floor():
    floor = fr.floor_triangles(DATA["walkmesh"], ".")
    assert fr.bounds(fr.sketch(DATA), floor) == (-1400.0, -2400.0, 1400.0, -800.0)
    assert fr.bounds([], ()) is None


def test_the_compass_is_the_games():
    """0 = south = toward the camera = -z; 64 = west = -x. The laying-out-ff9-fields frame."""
    assert [fr.facing_word(f) for f in (0, 64, 128, 192)] == ["south", "west", "north", "east"]
    assert fr.facing_word(32) == "south-west" and fr.facing_word(250) == "south"
    for face, (dx, dz) in ((0, (0, -1)), (64, (-1, 0)), (128, (0, 1)), (192, (1, 0))):
        vx, vz = fr.facing_vector(face)
        assert abs(vx - dx) < 1e-9 and abs(vz - dz) < 1e-9


def test_the_floor_is_read_from_a_quad_or_a_file(tmp_path):
    assert len(fr.floor_triangles(DATA["walkmesh"], tmp_path)) == 2
    (tmp_path / "wm.obj").write_text("v 0 0 0\nv 100 0 0\nv 100 0 100\nv 0 0 100\nf 1 2 3\nf 1 3 4\n",
                                     encoding="utf-8")
    tris = fr.floor_triangles({"obj": "wm.obj"}, tmp_path)
    assert len(tris) == 2 and tris[0][1] == (100.0, 0.0)


def test_a_floor_framed_from_the_camera_is_simply_not_drawn(tmp_path):
    assert fr.floor_triangles({}, tmp_path) == []
    assert fr.floor_triangles(None, tmp_path) == []
    assert fr.floor_triangles({"obj": "missing.obj"}, tmp_path) == []
    assert fr.floor_triangles({"quad": [[0, 0]]}, tmp_path) == []


def test_a_floor_file_outside_the_fields_folder_is_not_read(tmp_path):
    """The build's rule for a field file's asset paths, kept here too: a shared field file must not
    make the app open an arbitrary file."""
    outside = tmp_path / "wm.obj"
    outside.write_text("v 0 0 0\nv 1 0 0\nv 1 0 1\nf 1 2 3\n", encoding="utf-8")
    inside = tmp_path / "field"
    inside.mkdir()
    assert fr.floor_triangles({"obj": "../wm.obj"}, inside) == []
    assert fr.floor_triangles({"obj": str(outside)}, inside) == []
    assert len(fr.floor_triangles({"obj": "../wm.obj"}, inside, extra_root=tmp_path)) == 1



def test_the_sketch_marks_the_donors_carried_npcs_as_stock():
    from ff9mapkit.editor import fieldrefs
    data = {"object": [{"bin": "a.bin", "kind": "npc", "donor_idx": 5, "instances": [{"arg": 0, "x": 1, "z": 2}]},
                       {"bin": "b.bin", "kind": "prop", "instances": [{"arg": 0, "x": 3, "z": 4}]},
                       {"bin": "c.bin", "kind": "npc", "instances": [{"arg": 0}]}]}   # no spot: no mark
    got = [(m.key, m.kind, m.label, m.xz, m.stock) for m in fieldrefs.sketch(data)]
    assert got == [("object:0", "npc", "stock NPC 5", (1.0, 2.0), True),
                   ("object:1", "prop", "stock prop", (3.0, 4.0), True)]

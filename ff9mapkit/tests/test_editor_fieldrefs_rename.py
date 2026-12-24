"""``fieldrefs`` -- a rename takes the rows that named it along, and a delete says who it strands.

Renaming an NPC used to leave the choice it opens, the prop it holds and the cutscene it is cast in
naming nobody: nothing in the editor said so, and the next Check did. ``rename_refs`` follows a new
name through ONE list of reference sites -- the same list the Inspector's links are drawn from -- and
the flag half of that list is the build's own table, read through the build's own constants.

The fence that matters most is ``test_a_flag_rename_reaches_every_slot_the_build_resolves``: it builds
its file FROM ``flags``' constants, so a key the build learns to resolve tomorrow is a key this must
follow tomorrow.
"""
from __future__ import annotations

import copy

import pytest

from ff9mapkit import flags as F
from ff9mapkit.editor import fieldrefs as fr


def _field():
    return {
        "flag": [{"name": "gate_open", "index": 8720}, {"name": "spare", "index": 8721}],
        "npc": [{"name": "bob", "preset": "vivi", "dialogue": "I am bob", "speaker": "bob",
                 "requires_flag": "gate_open"},
                {"name": "ann", "preset": "vivi", "requires_flag_clear": 8720}],
        "marker": [{"name": "stage", "pos": [0, 0]}],
        "prop": [{"name": "staff", "prop": "barrel", "attach_to": "bob"}],
        "gateway": [{"name": "door", "to": 100, "set_flags": [{"flag": "gate_open", "value": 0}]}],
        "event": [{"name": "lever", "set_flag": ["Gate_Open", 1], "flag": "spare"}],
        "choice": [{"npc": "bob", "prompt": "bob?", "options": [
            {"text": "bob", "set_flag": ["gate_open", 1], "requires_flag_clear": "gate_open"}]}],
        "cutscene": {"actors": ["bob", "ann"], "requires_flag": "gate_open", "steps": [
            {"actor": "bob", "walk": "stage"}, {"actor": "ann", "walk": "@bob"}, {"actor": "ann", "follow": "bob"},
            {"actor": "bob", "path": ["stage", [10, 20], "bob", "0, 0"]}, {"say": "bob"},
            {"set_flag": ["gate_open", 1]}]},
        "startup": {"flags": [{"flag": "gate_open", "value": 1}]},
        "playable": [{"name": "hero", "available_when": "gate_open"}],
        "behavior": {"unit": [{"npc": "bob"}, {"npcs": ["ann", "bob"]}]},
    }


def _strings(v):
    """Every string value in a nested structure (keys are not values)."""
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from _strings(x)


# ------------------------------------------------------------------------------------- an NPC
def test_renaming_an_npc_takes_every_row_that_named_it():
    d = _field()
    d["npc"][0]["name"] = "rob"
    changed = fr.rename_refs(d, "npc", "bob", "rob")
    assert changed == ["prop:0", "choice:0", "cutscene", "behavior"]
    assert d["prop"][0]["attach_to"] == "rob" and d["choice"][0]["npc"] == "rob"
    cs = d["cutscene"]
    assert cs["actors"] == ["rob", "ann"]
    assert [s.get("actor") for s in cs["steps"]] == ["rob", "ann", "ann", "rob", None, None]
    assert cs["steps"][1]["walk"] == "@rob", "the author's @ was dropped"
    assert cs["steps"][2]["follow"] == "rob"
    assert cs["steps"][3]["path"] == ["stage", [10, 20], "rob", "0, 0"]
    assert d["behavior"]["unit"] == [{"npc": "rob"}, {"npcs": ["ann", "rob"]}]


def test_a_hubs_menu_goes_with_who_opens_it_and_with_its_flag():
    """Renaming the keeper of the hub used to be the way to a hub whose menu nobody could open."""
    data = {"flag": [{"name": "woken", "index": 8720}], "npc": [{"name": "Mogryo"}],
            "journey_menu": {"npc": "Mog", "prompt": "Mog", "requires_flag": "woken", "journeys": ["Mog"]}}
    assert fr.rename_refs(data, "npc", "Mog", "Mogryo") == ["journey_menu"]
    data["flag"][0]["name"] = "awake"
    assert fr.rename_refs(data, "flag", "woken", "awake") == ["journey_menu"]
    assert data["journey_menu"] == {"npc": "Mogryo", "prompt": "Mog", "requires_flag": "awake", "journeys": ["Mog"]}


def test_a_rename_leaves_words_alone():
    """A name is followed where it is a REFERENCE. The same word typed as text stays as typed."""
    d = _field()
    d["npc"][0]["name"] = "rob"
    fr.rename_refs(d, "npc", "bob", "rob")
    assert d["npc"][0]["dialogue"] == "I am bob" and d["npc"][0]["speaker"] == "bob"
    assert d["choice"][0]["prompt"] == "bob?" and d["choice"][0]["options"][0]["text"] == "bob"
    assert d["cutscene"]["steps"][4] == {"say": "bob"}


def test_a_target_a_marker_would_win_is_not_moved():
    """The build's registry is a marker first, then an NPC: ``walk = "bob"`` is the MARKER called bob."""
    d = _field()
    d["marker"].append({"name": "bob", "pos": [5, 5]})
    d["npc"][0]["name"] = "rob"
    fr.rename_refs(d, "npc", "bob", "rob")
    assert d["cutscene"]["steps"][1]["walk"] == "@bob"
    assert d["cutscene"]["actors"][0] == "rob", "the cast names an NPC whatever the markers are called"


def test_renaming_a_marker_moves_its_targets_only():
    d = _field()
    d["marker"][0]["name"] = "dais"
    assert fr.rename_refs(d, "marker", "stage", "dais") == ["cutscene"]
    assert d["cutscene"]["steps"][0]["walk"] == "dais"
    assert d["cutscene"]["steps"][3]["path"][0] == "dais"
    assert d["cutscene"]["actors"] == ["bob", "ann"]


# ------------------------------------------------------------------------------------- a flag
def test_renaming_a_flag_takes_every_reference_by_name():
    d = _field()
    d["flag"][0]["name"] = "gate_up"
    changed = fr.rename_refs(d, "flag", "gate_open", "gate_up")
    assert changed == ["event:0", "npc:0", "gateway:0", "choice:0", "cutscene", "startup", "playable:0"]
    assert d["npc"][0]["requires_flag"] == "gate_up"
    assert d["gateway"][0]["set_flags"][0]["flag"] == "gate_up"
    assert d["event"][0]["set_flag"] == ["gate_up", 1], "the build matches a flag name without regard to case"
    opt = d["choice"][0]["options"][0]
    assert opt["set_flag"] == ["gate_up", 1] and opt["requires_flag_clear"] == "gate_up"
    assert d["cutscene"]["requires_flag"] == "gate_up" and d["cutscene"]["steps"][5]["set_flag"] == ["gate_up", 1]
    assert d["startup"]["flags"][0]["flag"] == "gate_up" and d["playable"][0]["available_when"] == "gate_up"
    assert d["npc"][1]["requires_flag_clear"] == 8720, "a reference by its save bit is not a name"
    assert d["event"][0]["flag"] == "spare", "another flag was renamed along with it"


def _every_slot(name):
    """A file with a flag NAME in every slot ``flags.resolve_project_flags`` resolves -- built from
    that module's own tables, so a slot it gains is a slot this file gains."""
    def item():
        it = {k: name for k in F._FLAG_INDEX_KEYS}
        it.update({k: [name, 1] for k in F._FLAG_PAIR_KEYS})
        it["set_flags"] = [{"flag": name, "value": 1}]
        return it
    data = {"flag": [{"name": name, "index": 8720}]}
    for sec in F._FLAG_SECTIONS:
        row = item()
        row["options"], row["steps"] = [item()], [item()]
        data[sec] = [row, item()]
    data["gateway"][0][F._GATEWAY_LATER_KEY] = [{k: name for k in F._LATER_FLAG_KEYS}]
    data["startup"] = {"flags": [{"flag": name, "value": 1}]}
    data["playable"] = [{F._PLAYABLE_FLAG_KEY: name}]
    data["encounter"] = {k: name for k in F._ENCOUNTER_FLAG_KEYS}
    return data


@pytest.mark.parametrize("single_cutscene", [False, True])
def test_a_flag_rename_reaches_every_slot_the_build_resolves(single_cutscene):
    """THE LOCKSTEP FENCE. Rename the row and nothing else: the build refuses the file (an unknown
    name). Let ``rename_refs`` follow it: the build resolves every slot, and the old name is gone."""
    data = _every_slot("old_name")
    if single_cutscene:
        data["cutscene"] = data["cutscene"][0]
    data["flag"][0]["name"] = "new_name"
    with pytest.raises(ValueError, match="old_name"):
        F.resolve_project_flags(copy.deepcopy(data))
    changed = fr.rename_refs(data, "flag", "old_name", "new_name")
    assert changed, "nothing was followed"
    assert "old_name" not in set(_strings(data)), "a slot the build resolves still holds the old name"
    resolved = copy.deepcopy(data)
    F.resolve_project_flags(resolved)                   # no "unknown flag name" -- every slot resolved
    assert not [s for s in _strings({k: v for k, v in resolved.items() if k != "flag"})], \
        "the build left a name behind: a slot it does not resolve was written as if it did"


def test_the_links_and_the_rename_walk_one_list():
    """Every tie the card shows for a flag is a row the rename changes -- and nothing else is."""
    d = _field()
    shown = {r.key for r in fr.connections(d, "flag:0") if fr.flag_row(d, "x") is None}
    by_name = {r.key for r in fr.dependents(d, "flag:0")}
    d["flag"][0]["name"] = "gate_up"
    changed = set(fr.rename_refs(d, "flag", "gate_open", "gate_up"))
    assert changed == by_name
    assert changed <= shown and shown - changed == {"npc:1"}, "npc:1 uses the flag by its bit, not its name"


# ------------------------------------------------------------------------------------- when not to
@pytest.mark.parametrize("section, old, new", [
    ("npc", "bob", ""), ("npc", "", "rob"), ("npc", "bob", "bob"), ("npc", None, "rob"),
    ("flag", "gate_open", "Gate Open"),            # the same name to the build: nothing is broken
    ("gateway", "door", "gate"), ("prop", "staff", "wand"),      # nothing refers to these by name
])
def test_a_rename_that_breaks_nothing_changes_nothing(section, old, new):
    d = _field()
    before = copy.deepcopy(d)
    assert fr.rename_refs(d, section, old, new) == []
    assert d == before


def test_a_second_row_with_the_old_name_keeps_the_references():
    """Two NPCs called "bob": renaming one leaves a bob for the references to reach. Moving them
    would be a guess."""
    d = _field()
    d["npc"].append({"name": "bob", "preset": "vivi"})
    d["npc"][0]["name"] = "rob"
    before = copy.deepcopy(d)
    assert fr.rename_refs(d, "npc", "bob", "rob") == []
    assert d == before


@pytest.mark.parametrize("data", [None, [], "x", {"npc": "x"}, {"cutscene": [3]}, {"behavior": "x"},
                                  {"behavior": {"unit": ["x", {"npcs": "bob"}]}}, {"playable": "x"},
                                  {"choice": [{"options": "x"}]}, {"event": [{"set_flag": "bob"}]}])
def test_a_hand_edited_file_never_raises(data):
    assert fr.rename_refs(data, "npc", "bob", "rob") == []
    assert fr.dependents(data, "npc:0") == []
    assert isinstance(fr.stray_mentions(data, "bob"), list)


# ------------------------------------------------------------------------------------- a delete
def test_a_delete_names_the_rows_it_would_strand():
    d = _field()
    assert [(r.key, r.note) for r in fr.dependents(d, "npc:0")] == [
        ("prop:0", ""), ("choice:0", ""), ("cutscene", ""), ("behavior", "unit 1"), ("behavior", "unit 2")]
    assert [r.key for r in fr.dependents(d, "marker:0")] == ["cutscene"]


def test_a_flag_used_by_its_bit_is_not_stranded():
    d = _field()
    keys = [r.key for r in fr.dependents(d, "flag:0")]
    assert "npc:0" in keys and "npc:1" not in keys, \
        "npc:1 reads bit 8720 directly: it works with or without the [[flag]] row"


def test_nothing_is_stranded_when_a_namesake_remains():
    d = _field()
    d["npc"].append({"name": "bob", "preset": "vivi"})
    assert fr.dependents(d, "npc:0") == [], "the references would simply reach the other bob"
    assert [r.key for r in fr.dependents(d, "npc:1")] == ["cutscene", "behavior"], "ann has no namesake"


def test_a_row_nothing_names_strands_nothing():
    d = _field()
    for key in ("prop:0", "gateway:0", "event:0", "choice:0", "flag:1x", "cutscene", "npc:9", ""):
        assert fr.dependents(d, key) == []


# ------------------------------------------------------------------------------------- what it cannot follow
def test_a_block_it_does_not_read_is_named_not_skipped_silently():
    d = _field()
    d["behavior"]["route"] = {"post": "stage"}
    d["mechanism"] = [{"lever": "@stage"}]
    d["marker"][0]["name"] = "dais"
    fr.rename_refs(d, "marker", "stage", "dais")
    assert fr.stray_mentions(d, "stage") == ["behavior", "mechanism"]


def test_a_followed_file_has_no_strays():
    d = _field()
    d["npc"][0]["name"] = "rob"
    d["journey_menu"] = {"npc": "bob", "prompt": "bob"}         # the prompt is a text, and stays what it was
    fr.rename_refs(d, "npc", "bob", "rob")
    assert d["journey_menu"] == {"npc": "rob", "prompt": "bob"}
    assert fr.stray_mentions(d, "bob") == [], "the units it renamed are reported as left behind"


# ------------------------------------------------------------------------------------- the new ties
def test_the_new_sites_are_ties_too():
    d = _field()
    ties = {(r.verb, r.key, r.note) for r in fr.connections(d, "flag:0")}
    assert ("set on the way out through", "gateway:0", "") in ties
    assert ("when set, benches", "playable:0", "") in ties
    assert ("driven by a unit of", "behavior", "unit 1") in {(r.verb, r.key, r.note)
                                                             for r in fr.connections(d, "npc:0")}
    assert ("followed in a step of", "cutscene", "") in {(r.verb, r.key, r.note)
                                                         for r in fr.connections(d, "npc:0")}


def test_a_steps_actor_is_followed_but_not_listed_twice():
    """The cast tie already says the NPC is in the cutscene; a line per step would bury it."""
    d = _field()
    verbs = [r.verb for r in fr.connections(d, "npc:0") if r.key == "cutscene"]
    assert "in the cast of" in verbs and "directed by a step of" not in verbs

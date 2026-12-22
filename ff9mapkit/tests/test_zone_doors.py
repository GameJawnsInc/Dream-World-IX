"""The doors of a zone whose rooms come back changed, walked through the story (tools/zonekit: ``registry.stretches``, ``checks.check_turns`` and what
stands on them).

One small town. The flood turns the hub and the lane, the dawn turns the hub again, the drop into the cave goes one way, and a dream of the hub is
entered by a scene alone. Each test changes one thing in the plan or in one room's file and asks what the check says, or what ``zone.py rooms`` writes.
The last test asks nobody: it plays random towns door by door and compares.
"""
import random
import re

import pytest

from .test_zone_tool import _files, _room, _zone, checks, registry, scaffold

IDS = {"start": 32000, "hub": 32001, "lane": 32002, "cave": 32003, "hub_dawn": 32004, "hub_flood": 32005, "hub_dream": 32006, "lane_flood": 32007}


def _row(key, *more, of=None, fid=None):
    head = [f'state_of = "{of}"', 'changes = "wet"'] if of else [f'title = "Try {key}"', 'subject = "x"']
    return "\n".join(["[[room]]", f'key = "{key}"', f"id = {fid or IDS[key]}", *head, *more, 'leader = "vivi"', ""])


def _beat(n, where, *more):
    return "\n".join(["[[beat]]", f'id = "S0{n}"', f'room = "{where}"', 'what = "a"', 'does = "a"', *more, ""])


HEAD = '[zone]\ntitle = "Town"\nprefix = "ZT"\nentry = "start"\nflag_base = 12000\nstory_flags = 12200\nsun = [0.40, 0.50, -0.77]\n'
DREAM = _row("hub_dream", 'from = "flood"', "exits = {}", "by_scene = true", of="hub")
FLAGS = '[[flag]]\nname = "flood"\nindex = 12200\n[[flag]]\nname = "dawn"\nindex = 12201\n[[flag]]\nname = "arrived"\nindex = 12202\n'
TOWN = "\n".join([
    HEAD, _row("start", 'exits = { to_hub = ["hub", 1], to_lane = ["lane", 1] }'),
    _row("hub", 'exits = { to_start = ["start", 1], to_lane = ["lane", 2], drop = ["cave", 1] }', 'one_way = ["drop"]', "save = true"),
    _row("lane", 'exits = { to_start = ["start", 2], to_hub = ["hub", 2] }'), _row("cave", 'exits = { out = ["start", 3] }', 'one_way = ["out"]', 'fights = "set"'),
    _row("hub_dawn", 'from = "dawn"', of="hub"), _row("hub_flood", 'from = "flood"', of="hub"), DREAM, _row("lane_flood", 'from = "flood"', of="lane"),
    _beat(1, "start", 'sets = "arrived"'), _beat(2, "cave", 'sets = ["flood"]'), _beat(3, "hub_flood", 'sets = ["dawn"]'), _beat(4, "hub_dawn"), FLAGS])
OWN = '[[flag]]\nname = "rope"\nindex = {0}\n'                          # a flag that no beat sets: the rope lies in a chest


def _door(ex, *rows, gate=""):
    later = ", ".join(f"{{ requires_flag = {f!r}, to = {IDS.get(k, k)} }}" if isinstance(f, int) else f'{{ requires_flag = "{f}", to = {IDS.get(k, k)} }}' for f, k in rows)
    return f'[[gateway]]\nname = "{ex}"\n{gate}' + (f"later = [{later}]\n" if rows else "")


HUB, LANE = _door("to_hub", ("flood", "hub_flood"), ("dawn", "hub_dawn")), _door("to_lane", ("flood", "lane_flood"))
RIGHT = {"start": HUB + LANE, "hub": LANE, "lane": HUB, "cave": "", "hub_dawn": LANE, "hub_flood": LANE, "hub_dream": "", "lane_flood": HUB}


def _town(tmp, text=TOWN, ids=(), **files):
    """What the check says of the town, notes left out. ``files`` replaces the logic file of a room (None: it has none)."""
    out = {}
    for key, body in {**RIGHT, **files}.items():
        out |= {} if body is None else _room(key, FLAGS + body, field=f"id = {dict(ids).get(key) or IDS[key]}")
    return [str(f) for f in _files(out, text)(tmp) if f.level != "note"]


def _load(tmp, text=TOWN):
    return registry.load(_zone(tmp, text))


# --------------------------------------------------------------------------- the walk
def test_where_the_player_can_stand(tmp_path):
    z = _load(tmp_path)
    assert z.later == {"hub": ["hub_flood", "hub_dawn"], "lane": ["lane_flood"]}                # the story's order, not the table's
    assert [(sorted(flags), sorted(here)) for flags, here in z.walked] == [
        ([], ["cave", "hub", "lane", "start"]), (["arrived"], ["cave", "hub", "lane", "start"]),
        (["arrived", "flood"], ["cave", "hub_dream", "hub_flood", "lane_flood", "start"]),
        (["arrived", "dawn", "flood"], ["cave", "hub_dawn", "hub_flood", "lane_flood", "start"])]        # the dawn comes while he stands in hub_flood
    assert z.rooms["lane_flood"]["exits"] == z.rooms["lane"]["exits"] and z.rooms["hub_dawn"]["one_way"] == ["drop"]
    assert registry.door_problems(z) == [] and registry.later_dead_ends(z) == []
    assert {k: sorted(registry.incoming(z, k)) for k in ("hub_flood", "hub_dawn", "lane_flood", "hub_dream")} == {"hub_flood": [1, 2], "hub_dawn": [1, 2], "lane_flood": [1, 2], "hub_dream": []}
    flood, dawn = {"flood"}, {"flood", "dawn"}
    assert [registry.leads(z, "hub", f) for f in ((), flood, dawn, {"dawn"})] == ["hub", "hub_flood", "hub_dawn", "hub_dawn"]
    assert [registry.leads(z, "hub_flood", f) for f in ((), flood, dawn)] == [None, "hub_flood", "hub_dawn"]
    assert registry.leads(z, "hub_dream", flood) == "hub_dream" and registry.leads(z, "hub_flood", dawn) == "hub_dawn"


def test_a_night_that_comes_and_goes(tmp_path):
    """The flood runs off while the player stands in the flooded hub: its doors lead to the dry lane again."""
    text = TOWN.replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), _beat(3, "hub_flood", 'clears = ["flood"]') + _beat(5, "hub", 'sets = ["dawn"]'))
    z = _load(tmp_path, text)
    assert [sorted(flags) for flags, _here in z.walked] == [[], ["arrived"], ["arrived", "flood"], ["arrived"], ["arrived", "dawn"]]
    assert "hub" in z.walked[3][1] and "lane_flood" not in z.walked[3][1] and "lane_flood" not in z.walked[4][1]
    assert not [f for f in _town(tmp_path / "x", text) if "door" in f]
    straight = text.replace(_row("hub_flood", 'from = "flood"', of="hub"), _row("hub_flood", 'from = "flood"', 'exits = { to_start = ["start", 1], to_lane = ["lane_flood", 2], drop = ["cave", 1] }',
                                                                               'one_way = ["drop"]', of="hub"))
    assert any("hub_flood: the door to_lane is open while flood is not set, and leads to lane_flood" in f for f in _town(tmp_path / "y", straight, hub_flood=""))


def test_a_flag_that_comes_twice_keeps_its_first_place(tmp_path):
    """The flood, the dawn, and the flood once more: the hub of the dawn still comes after the hub of the flood."""
    z = _load(tmp_path, TOWN.replace(_beat(4, "hub_dawn"), _beat(4, "hub_dawn", 'clears = ["flood"]') + _beat(5, "cave", 'sets = ["flood"]')))
    assert z.later["hub"] == ["hub_flood", "hub_dawn"] and registry.now(z, "hub", {"flood", "dawn"}) == "hub_dawn"
    assert [sorted(flags) for flags in z.plays["cave"]] == [["arrived"], ["arrived", "dawn"]] and "lane" in z.walked[-2][1] and "lane_flood" in z.walked[-1][1]


def test_a_plan_whose_beats_say_nothing_of_flags_is_checked_too(tmp_path):
    """Nobody says yet when the flood comes, so the player may stand anywhere when it does."""
    text = TOWN[:TOWN.index("[[beat]]")] + _beat(1, "start") + FLAGS
    got = _town(tmp_path, text, start=LANE)
    assert any("hub_flood: these doors do not lead here yet once flood is set: start.to_hub." in g for g in got) and any("hub_dawn: these doors" in g and "start.to_hub" in g for g in got), got


def _script(*scenes, rest=""):
    """A story.toml: (id, room, the flags the scene sets), ..."""
    return '[story]\ntitle = "T"\n[[character]]\nname = "Vivi"\n[[act]]\nid = "I"\ntitle = "One"\n' + "".join(
        f'[[scene]]\nid = "{n}"\nact = "I"\ntitle = "a"\nroom = "ZT_{room.upper()}"\nplayer = "Vivi"\ncast = ["Vivi"]\nsets = [{", ".join(f"{chr(34)}{f}{chr(34)}" for f in sets)}]\n'
        'lines = [{ who = "Vivi", say = "Um..." }]\n' for n, room, sets in scenes) + rest


def _told(tmp, beats, scenes=(), rest=""):
    """The town with other beats [(n, room, more columns...)] and a script beside it: (the zone, what the check says)."""
    d = _zone(tmp, TOWN[:TOWN.index("[[beat]]")] + "".join(_beat(*b) for b in beats) + FLAGS)
    if scenes or rest:
        (d / "story.toml").write_text(_script(*scenes, rest=rest), encoding="utf-8")
    z = registry.load(d)
    return z, [str(f) for f in checks.run(z, live={}, others=[], repo=tmp)]


FLOODED, DAWNED = ["hub_flood", "hub_dawn"], ["hub_dawn", "hub_flood"]                                      # the table has the dawn first
FLAG = '[[flag]]\nname = "{0}"\nset_by = "a fight"\n'


@pytest.mark.parametrize("beats,scenes,rest,order,unsaid", [
    ([(1, "cave", 'sets = ["flood"]'), (2, "cave", 'sets = ["dawn"]')], [("S1", "cave", ["dawn"]), ("S2", "cave", ["flood"])], "", FLOODED, []),              # both say it: the beats
    ([(1, "cave", 'sets = ["dawn"]')], [("S1", "cave", ["flood"]), ("S2", "cave", ["dawn"])], "", FLOODED, []),                                    # other ids: the flag joins them
    ([(5, "cave", 'sets = ["flood"]')], [("A", "cave", ["flood"]), ("B", "cave", ["dawn"])], FLAG.format("dawn"), FLOODED, []),                    # ... and not where its id would put it
    ([], [("S1", "cave", ["flood"]), ("S2", "cave", ["dawn"])], "", FLOODED, []),                                                                  # the script alone
    ([(1, "start"), (2, "cave"), (3, "cave", 'sets = ["dawn"]')], [("S01", "start", []), ("S9", "cave", ["flood"]), ("S02", "cave", []), ("S03", "cave", ["dawn"])], FLAG.format("dawn"),
     FLOODED, []),                                                                                                                                # a new scene stands where it plays, not by its number
    ([(1, "start"), (2, "cave"), (3, "cave", 'sets = ["dawn"]')], [("S02", "cave", ["flood"])], FLAG.format("dawn"), FLOODED, []),                 # one each, by the scene's id
    ([(3, "cave", 'sets = ["dawn"]')], [("S01", "start", []), ("S02", "cave", ["flood"]), ("S03", "cave", [])], FLAG.format("dawn"), FLOODED, []),  # a scene without a beat, before
    ([(1, "cave", 'sets = ["dawn"]')], [("S01", "cave", []), ("S02", "cave", ["flood"])], FLAG.format("dawn"), DAWNED, []),                        # ... and behind
    ([(1, "start"), (2, "cave", 'sets = ["flood"]')], [("S01", "start", []), ("S03", "cave", ["dawn"])], FLAG.format("flood"), FLOODED, []),       # a beat and a scene apart: by their ids
    ([(1, "start"), (3, "cave", 'sets = ["dawn"]')], [("S01", "start", []), ("S02", "cave", ["flood"])], FLAG.format("dawn"), FLOODED, []),
    ([(1, "cave", 'sets = ["flood", "dawn"]')], [], "", FLOODED, []),                                                                              # one beat: as it is written there
    ([(1, "cave", 'sets = ["dawn"]')], [], "", DAWNED, ["flood"]), ([(1, "cave", 'sets = ["arrived"]')], [], "", DAWNED, ["flood", "dawn"]),
    ([(1, "cave", 'sets = ["dawn"]')], [("S01", "cave", ["dawn"])], FLAG.format("flood"), DAWNED, ["flood"]),                                      # somebody sets it, nobody says when
    ([], [], "", DAWNED, ["flood", "dawn"])])
def test_who_says_what_comes_first(tmp_path, beats, scenes, rest, order, unsaid):
    """The beats, with what the script adds under the same ids, and its other scenes between them. A flag of which nobody says when it is set comes last,
    and then the check says that."""
    z, got = _told(tmp_path, beats, scenes, rest)
    assert z.later["hub"] == order
    assert [f for f in ("flood", "dawn") if any(g.startswith(f"warning: flag {f}: nobody says when it is set") for g in got)] == unsaid


def test_acts_come_in_their_own_order(tmp_path):
    """The Screenplay tab moves an act by its row alone: its scenes stay where they are in the file, and are read act by act."""
    text = _script(("S2", "cave", ["dawn"]), ("S1", "cave", ["flood"])).replace('id = "S1"\nact = "I"', 'id = "S1"\nact = "0"')
    for n, (acts, order) in enumerate((('[[act]]\nid = "0"\ntitle = "Before"\n[[act]]', FLOODED), ('[[act]]', DAWNED))):
        d = _zone(tmp_path / str(n), TOWN[:TOWN.index("[[beat]]")] + FLAGS)
        (d / "story.toml").write_text(text.replace("[[act]]", acts, 1) + ('[[act]]\nid = "0"\ntitle = "After"\n' if n else ""), encoding="utf-8")
        assert registry.load(d).later["hub"] == order


def test_a_tide_that_comes_twice(tmp_path):
    """The plan has the first flood and the ebb. The second flood stands in the script alone, behind both, and is no second word for the first."""
    beats = [(1, "cave", 'sets = ["flood"]'), (2, "hub_flood", 'clears = ["flood"]'), (4, "lane_flood")]
    z, got = _told(tmp_path, beats, [("S01", "cave", ["flood"]), ("S02", "hub_flood", []), ("S03", "cave", ["flood"]), ("S04", "lane_flood", [])])
    assert [(s.id, s.sets) for s in z.told][:4] == [("S01", ["flood"]), ("S02", []), ("S03", ["flood"]), ("S04", [])] and "flood" in z.plays["lane_flood"][0]
    assert not any("beat S04" in g or "guess" in g for g in got), got
    names = [("Rain", "cave", ["flood"]), ("Ebb", "hub_flood", []), ("Rain again", "cave", ["flood"])]             # with names of its own the first still belongs to its beat
    assert [(s.id, s.sets) for s in _told(tmp_path / "names", beats, names)[0].told if s.id and s.sets] == [("S01", ["flood"]), ("Rain again", ["flood"])]


def test_a_scene_in_two_rooms_has_two_beats(tmp_path):
    """S02 begins in the cave and ends in the lane, where the flood comes. Its flag belongs to its second beat, and what follows it stands behind both."""
    beats = [(1, "start"), ("2", "cave"), ("2, second half", "lane"), (4, "hub", 'sets = ["dawn"]')]
    scenes = [("S01", "start", []), ("S02", "cave", ["flood"]), ("S1b", "start", []), ("S04", "hub", ["dawn"])]
    for n, sets in enumerate(((), ('sets = ["flood"]',))):
        z, got = _told(tmp_path / str(n), [beats[0], beats[1], (*beats[2], *sets), beats[3]], scenes, FLAG.format("dawn"))
        assert [(s.id, s.sets) for s in z.told[:5]] == [("S01", []), ("S02", []), ("S02, second half", ["flood"]), ("S1b", []), ("S04", ["dawn"])]
        assert not any("sets it too" in g for g in got), got
    early = _told(tmp_path / "early", beats, [scenes[0], ("S9", "start", []), *scenes[1:]], FLAG.format("dawn"))[0]
    assert [s.id for s in early.told[:4]] == ["S01", "S9", "S02", "S02, second half"]                               # what comes before it stands in front of both
    halves = [beats[0], (*beats[1], 'sets = ["dawn"]'), *beats[2:3], (4, "hub_dawn")]
    assert not any("is a guess" in g for g in _told(tmp_path / "sure", halves, [scenes[0], ("S9", "cave", ["flood"]), *scenes[1:2]], FLAG.format("dawn"))[1])     # ... and that is no guess
    own = _told(tmp_path / "own", [beats[0], beats[1], beats[2], beats[3]], [("S01", "start", []), ("S02", "cave", ["flood"]), ("S02, second half", "lane", []), ("S04", "hub", ["dawn"])])[0]
    assert [(s.id, s.sets) for s in own.told[1:3]] == [("S02", ["flood"]), ("S02, second half", [])]                # the script has two scenes itself: each is its own beat's


def test_a_beat_may_need_what_a_scene_of_no_known_place_sets(tmp_path):
    """The scene stands behind S01 in the script and has a number behind S03, which only the plan has. It may come before S03 or after it: so S03 may ask for its flag."""
    beats = [(1, "start"), (3, "cave", 'needs = ["arrived"]')]
    for n, (scenes, said) in enumerate((([("S01", "start", []), ("S9", "start", ["arrived"]), ("S8", "start", [])], False), ([("S01", "start", []), ("S9", "start", ["arrived"])], True))):
        assert any("beat S03: needs arrived, and no beat before it sets that" in g for g in _told(tmp_path / str(n), beats, scenes)[1]) == said


@pytest.mark.parametrize("beats,scenes,guess", [
    ([("ell", "start"), ("low", "cave", 'sets = ["dawn"]')], [("Rain", "cave", ["flood"])], True),                                                 # names, and no number says which is first
    ([("B1", "start"), ("B2", "hub"), ("B3", "cave", 'sets = ["dawn"]')], [("T1", "start", []), ("T2", "cave", ["flood"])], True),                # ... nor for the scene before it
    ([(1, "start"), (3, "cave", 'sets = ["dawn"]')], [("S2", "cave", ["flood"])], False), ([(1, "start"), (3, "cave", 'sets = ["dawn"]')], [("2", "cave", ["flood"])], True),
    ([(1, "start"), (3, "cave", 'sets = ["dawn"]')], [("S01", "start", []), ("Rain", "cave", ["flood"]), ("S03", "cave", [])], False),              # it stands between two that have a beat
    ([(1, "start"), (3, "cave", 'sets = ["dawn"]')], [("S7", "cave", ["flood"]), ("S4", "start", [])], True),                                       # a later scene has a lower number: so these say nothing
    ([(1, "cave", 'sets = ["dawn"]'), (2, "start")], [("S7", "cave", ["flood"]), ("S02", "start", [])], True),                                      # so has the next one that has a beat
    ([(5, "start"), (3, "cave", 'sets = ["dawn"]')], [("S4", "cave", ["flood"])], True),                                                            # nor do the plan's
    ([(4, "cave", 'sets = ["dawn"]'), (2, "start")], [("S01", "cave", ["flood"]), ("S02", "start", [])], True),
    ([(9, "start"), (2, "start"), (4, "cave", 'sets = ["dawn"]')], [("S09", "start", []), ("S02", "start", []), ("S3", "cave", ["flood"])], False),  # what lies before the last pair says nothing here
    ([(1, "start"), (3, "cave")], [("Rain", "cave", ["flood"]), ("Dawn", "cave", ["dawn"])], False),                                               # no beat changes anything
    ([(1, "start"), (3, "cave", 'sets = ["dawn"]')], [("Rain", "cave", ["arrived"])], False)])
def test_an_order_that_nobody_says(tmp_path, beats, scenes, guess):
    got = _told(tmp_path, beats, scenes, "".join(FLAG.format(f) for f in ("flood", "dawn")))[1]
    who = next((sid for sid, _where, sets in scenes if "flood" in sets), "")
    assert any(f"story.toml: nothing says whether the scene {who} comes before or after" in g for g in got) == guess == any("is a guess" in g for g in got), got


def test_a_scene_without_a_known_place_is_not_judged_by_it(tmp_path):
    """The script has names, the plan has numbers, and only the plan says when the flood comes. Its scene in the dry lane may come before that. Said once for all of them."""
    beats = [(1, "start", 'sets = ["arrived"]'), (2, "cave", 'sets = ["flood"]'), (4, "hub_flood", 'sets = ["dawn"]')]
    got = _told(tmp_path, beats, [("Rain", "lane", []), ("Walk", "start", []), ("Talk", "lane", [])])[1]
    assert [g for g in got if "is a guess" in g and "whether the scenes Rain, Talk come before or after S02, S04 of the plan's beats" in g] and not any("scene Rain" in g or "scene Talk" in g for g in got), got


def test_a_scene_is_asked_what_a_beat_is_asked(tmp_path):
    """Two of the script's scenes have no beat. One plays in the lane as it was, long after the flood; it may play in the flooded one, or turn the lane itself."""
    beats = [(1, "start", 'sets = ["arrived"]'), (2, "cave", 'sets = ["flood"]'), (4, "hub_flood", 'sets = ["dawn"]')]
    for n, (scene, said) in enumerate(((("S03", "lane", []), "scene S03: plays in lane, which has been lane_flood since flood was set"), (("S03", "lane_flood", []), None),
                                       (("S01b", "lane_flood", []), "scene S01b: plays in lane_flood, which is there only after flood, and nothing before it sets that"),
                                       (("S01b", "lane_flood", ["flood"]), None), (("S03", "hub_dream", []), None))):
        got = [g for g in _told(tmp_path / str(n), beats, [scene])[1] if "scene S0" in g and "plays in" in g]
        assert (len(got) == 1 and said in got[0]) if said else got == [], got
    late = [("S01", "start", ["arrived"]), ("S9", "cave", ["flood"]), ("S3", "lane", []), ("S04", "hub_flood", ["dawn"])]
    assert any("scene S3: plays in lane, which has been lane_flood" in g for g in _told(tmp_path / "late", [beats[0], beats[2]], late)[1])     # a number out of order: the script says where it stands
    for n, sets in enumerate((["flood"], [])):                                                                  # its own flag makes the lane what it plays in
        got = _told(tmp_path / f"own{n}", [(1, "start"), (3, "hub_flood")], [("S01", "start", []), ("S02", "lane_flood", sets), ("S03", "hub_flood", [])], FLAG.format("flood"))[1]
        assert not any("scene S02: plays in lane_flood" in g for g in got), got                                 # and so may a fight that only a [[flag]] row names (set_by)
    got = _told(tmp_path / "nobody", [(1, "start"), (3, "hub")], [("S01", "start", []), ("S02", "lane_flood", []), ("S03", "cave", ["flood"])])[1]
    assert any("scene S02: plays in lane_flood, which is there only after flood" in g for g in got), got


def test_the_script_does_not_make_the_night_last_for_ever(tmp_path):
    """A scene cannot say that it clears a flag; the beat says it. And a scene in another place than the beat of its flag has more flags: they count there."""
    beats = [(1, "start", 'sets = ["arrived"]'), (2, "cave"), (3, "hub_flood", 'clears = ["flood"]'), (4, "hub")]
    z, got = _told(tmp_path, beats, [("S01", "start", ["arrived"]), ("S02", "cave", ["flood"]), ("S04", "hub", ["dawn"])])
    assert [sorted(flags) for flags, _here in z.walked] == [[], ["arrived"], ["arrived", "flood"], ["arrived"], ["arrived", "dawn"]] and not any("has been hub_flood" in g for g in got)


# --------------------------------------------------------------------------- the files of built rooms
def test_right_files_raise_nothing(tmp_path):
    assert _town(tmp_path) == []


@pytest.mark.parametrize("key,body,said", [
    ("start", LANE, ["hub_flood: these doors do not lead here yet once flood is set: start.to_hub.", "hub_dawn: these doors do not lead here yet once dawn is set: start.to_hub."]),
    ("hub_dawn", "", ["lane_flood: these doors do not lead here yet once flood is set: hub_dawn.to_lane."]),       # it came after the flood that turned the lane
    ("lane_flood", "", ["hub_flood: these doors do not lead here yet once flood is set: lane_flood.to_hub.", "hub_dawn: these doors do not lead here yet once dawn is set: lane_flood.to_hub."]),
    ("lane_flood", _door("to_hub", ("dawn", "hub_dawn")), ["hub_flood: these doors do not lead here yet once flood is set: lane_flood.to_hub."]),
    ("hub", "", []), ("lane", "", []),                                                              # by the flood nobody stands in these any more
    ("start", _door("to_hub", ("dawn", "hub_dawn"), ("flood", "hub_flood")) + LANE, ["the door to_hub leads to hub_flood in zt_start.field.toml when the plan has it lead to hub_dawn (dawn, flood set)"]),
    ("lane_flood", _door("to_hub", ("flood", "hub_flood"), ("dawn", "hub")), ["hub_dawn: these doors do not lead here yet once dawn is set: lane_flood.to_hub."]),       # back to the old hub
    ("hub_flood", LANE + _door("to_start", ("dawn", "cave")), ["the door to_start turns to 32003 by dawn in zt_hub_flood.field.toml, and the plan does not know of it. So"])])
def test_one_door_wrong(tmp_path, key, body, said):
    got = _town(tmp_path, **{key: body})
    assert len(got) == len(said) and all(w in g for w, g in zip(sorted(said), sorted(got))) or all(any(w in g for g in got) for w in said) and len(got) == len(said), got


@pytest.mark.parametrize("scene,asked", [
    ('set_flags = [{ flag = "flood" }]\nthen_warp = 32005\nthen_entrance = 1\nsteps = []', False), ("then_warp = 32005\nthen_entrance = 1\nsteps = [{ set_flag = [12200, 1] }]", False),
    ('then_warp = 32005\nthen_entrance = 1\nsteps = [{ mechanism = "sluice" }]\n[[mechanism]]\nname = "sluice"\nflag = "flood"', False),
    ('set_flags = [{ flag = "flood" }]\nsteps = []', True), ('set_flags = [{ flag = "dawn" }]\nthen_warp = 32004\nthen_entrance = 1\nsteps = []', True), (None, True)])
def test_a_scene_that_turns_its_own_room_and_leaves_it(tmp_path, scene, asked):
    """The flood rises in the hub. When the scene ends in the flooded hub, nobody uses the doors of the old one after that. When the party stays, they do."""
    text = TOWN.replace(_beat(2, "cave", 'sets = ["flood"]'), _beat(2, "hub", 'sets = ["flood"]'))
    got = _town(tmp_path, text, hub="" if scene is None else f"[[cutscene]]\n{scene}\n")
    assert any("lane_flood: these doors do not lead here yet once flood is set: hub.to_lane" in g for g in got) == asked, got


def test_the_walk_takes_the_boat_too(tmp_path):
    """The flood shuts every door into the lane, and a menu row leads there: so the doors of the flooded lane are used. Not when the row comes from before the
    lane is flooded: that row itself is named then, and not the lane's file."""
    shut = _door("to_lane", ("flood", "lane_flood"), gate='requires_flag_clear = "flood"\n')
    boat = '[[choice]]\noptions = [{{ text = "Row over", warp = 32007, entrance = 1{0} }}]\n'
    files = {"hub_flood": shut, "hub_dawn": shut, "lane_flood": ""}
    got = _town(tmp_path, start=HUB + shut + boat.format(', requires_flag = "flood"'), **files)
    assert any("hub_flood: these doors do not lead here yet once flood is set: lane_flood.to_hub." in g for g in got) and not any("Row over" in g for g in got), got
    late = [g for g in _town(tmp_path / "late", start=HUB + shut + boat.format(', requires_flag = "dawn"'), **files) if "lane_flood.to_hub" in g]
    assert len(late) == 1 and "hub_dawn: these doors do not lead here yet once dawn is set" in late[0], late                                   # nobody rows over before the dawn
    scene = _town(tmp_path / "scene", start=HUB + shut + "[[cutscene]]\nthen_warp = 32007\nthen_entrance = 1\nrequires_flag = 12200\nsteps = []\n", **files)
    assert len(scene) == 1 and "lane_flood: nobody gets into this room" in scene[0] and "say by_scene = true if a scene brings the party" in scene[0], scene      # that one is asked about
    hole, late = HOLE.replace('hole = ["hub_dawn", 7]', 'hole = ["hub_flood", 7]'), _door("hole", ("dawn", "hub_dawn"))
    lift = _town(tmp_path / "lift", hole, start=HUB + shut + "[[platform]]\nwarp_to = 32007\nwarp_entrance = 1\n",
                 **{**files, "lane": HUB + late.replace("later", 'requires_flag = "flood"\nlater'), "lane_flood": HUB + late})
    assert len(lift) == 1 and "a lift of zt_start.field.toml leads to lane_flood, which is not there before flood is set" in lift[0], lift


def test_the_bed_that_ends_the_night(tmp_path):
    """The row clears the flag and leads into the room as it is by day. Then the party stands there, and not in the room of the night."""
    text = TOWN.replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), _beat(3, "hub_flood", 'clears = ["flood"]') + _beat(5, "hub", 'sets = ["dawn"]'))
    bed = '[[choice]]\noptions = [{{ text = "Sleep", warp = {0}, entrance = 1, {1} = {2} }}]\n'
    for n, (to, writes, value, said) in enumerate(((32001, "set_flag", '["flood", 0]', None), (32001, "set_flags", '[{ flag = "flood", value = 0 }]', None),
                                                    (32005, "set_flag", '["flood", 0]', "leads to hub_flood, which is hub by then: write 32001"),
                                                    (32001, "set_flag", '["arrived", 0]', "leads to hub, which is hub_flood for part of the time"))):
        got = _town(tmp_path / str(n), text, hub_flood=LANE + bed.format(to, writes, value))
        assert [g for g in got if "Sleep" in g] == [] if said is None else any(said in g for g in got if "Sleep" in g), got
    straight = text.replace(_row("hub_flood", 'from = "flood"', of="hub"), _row("hub_flood", 'from = "flood"', 'exits = { to_start = ["start", 1], to_lane = ["lane_flood", 2] }', of="hub"))
    assert not any("the door to_lane is open while" in g for g in _town(tmp_path / "left", straight, hub_flood=LANE + bed.format(32001, "set_flag", '["flood", 0]')))
    assert any("the door to_lane is open while" in g for g in _town(tmp_path / "stays", straight, hub_flood=LANE))


def test_the_weir_lets_the_water_in_and_out(tmp_path):
    """One scene of the lane floods the hub and ends there, another lets the water run off and ends in the lane. After that nobody stands in the flooded hub, and its door into the
    flooded lane leads nobody wrong."""
    text = TOWN.replace(_beat(2, "cave", 'sets = ["flood"]') + "\n" + _beat(3, "hub_flood", 'sets = ["dawn"]') + "\n" + _beat(4, "hub_dawn"), "\n".join(
        [_beat(2, "lane", 'sets = ["flood"]'), _beat(3, "lane_flood", 'clears = ["flood"]')])).replace(_row("hub_flood", 'from = "flood"', of="hub"), _row(
            "hub_flood", 'from = "flood"', 'exits = { to_start = ["start", 1], to_lane = ["lane_flood", 2] }', of="hub"))
    assert text.count("[[beat]]") == 3
    scenes = "".join(f'[[cutscene]]\nset_flags = [{{ flag = "flood", value = {v} }}]\nthen_warp = {to}\nthen_entrance = 1\nsteps = []\n' for v, to in ((1, 32005), (0, 32002)))
    got = _town(tmp_path, text, lane=HUB + scenes, lane_flood=HUB + scenes)
    assert not any("to_lane is open while flood is not set" in g for g in got), got


def test_a_menu_row_between_two_changes_needs_a_flag_of_its_own(tmp_path):
    rows = ", ".join(f'{{ text = "Up", warp = {to}, entrance = 1, {gate} }}' for to, gate in ((32001, 'requires_flag_clear = "flood"'), (32005, 'requires_flag = "flood"'), (32004, 'requires_flag = "dawn"')))
    got = [g for g in _town(tmp_path, start=RIGHT["start"] + f"[[choice]]\noptions = [{rows}]\n") if "Up" in g]
    assert len(got) == 1 and "leads to hub_flood, which is hub_dawn for part of the time" in got[0] and "A row takes one flag: the time between two changes needs one of its own" in got[0], got
    once = [g for g in _town(tmp_path / "once", start=RIGHT["start"] + '[[choice]]\noptions = [{ text = "Up", warp = 32002, entrance = 1 }]\n') if "Up" in g]
    assert len(once) == 1 and "A row takes one flag" not in once[0], once


@pytest.mark.parametrize("gate,named", [("", True), ("blocked = true\nblocked_scenario_max = 300\n", False), ('requires_flag = "arrived"\nblocked = true\nblocked_scenario_min = 9600\n', False),
                                        ("blocked_scenario_max = 300\n", True), ('requires_flag = "arrived"\n', True)])
def test_a_door_that_the_story_counter_shuts(tmp_path, gate, named):
    """The plan does not know the game's own counter, so nobody can tell whether such a door is open."""
    got = _town(tmp_path, HOLE, lane=HUB + _door("hole", gate=gate), lane_flood=HUB + _door("hole", gate='requires_flag = "dawn"\n'))
    assert any("lane: the door hole is open while dawn is not set" in g for g in got) == named, got


def test_a_door_that_brings_the_flood_itself(tmp_path):
    """It writes its flags after it has chosen its way, so it leads into the dry hub that once, whatever its `later` rows say. One that clears a flag does the same. Where it leads to a
    room that does not change by that, nothing is wrong."""
    brings = "set_flags = [{ flag = \"flood\" }]\n"
    for n, (key, door, said) in enumerate((("cave", _door("out", gate=brings), None), ("lane", _door("to_hub", ("flood", "hub_flood"), ("dawn", "hub_dawn"), gate=brings), "comes into hub, which is hub_flood by then"),
                                           ("lane", _door("to_hub", ("flood", "hub_flood"), ("dawn", "hub_dawn"), gate='requires_flag = "rope"\n' + brings), "comes into hub, which is hub_flood by then"),
                                           ("lane_flood", _door("to_hub", ("flood", "hub_flood"), ("dawn", "hub_dawn"), gate=brings.replace(' }', ', value = 0 }')), "comes into hub_flood, which is hub by then"))):
        got = [g for g in _town(tmp_path / str(n), **{key: OWN.format(12056) + door}) if "changes the story's flags" in g]
        assert (len(got) == 1 and said in got[0]) if said else got == [], got


def test_nobody_asks_for_a_door_behind_shut_ones(tmp_path):
    """The flood shuts every way into the lane, so the doors of the flooded lane lead nobody wrong. With one of them open again, they do."""
    shut = _door("to_lane", ("flood", "lane_flood"), gate='requires_flag_clear = "flood"\n')
    files = {"start": HUB + shut, "hub_flood": shut, "hub_dawn": shut, "lane_flood": ""}
    assert not any("lane_flood.to_hub" in g for g in _town(tmp_path, **files))
    assert any("lane_flood.to_hub" in g for g in _town(tmp_path / "open", **{**files, "hub_dawn": LANE}))


def test_a_half_written_file_hides_nothing(tmp_path):
    """The kit writes set_flag as [flag, 1], and a hand may write the same here: that row is named, and the other rooms are looked at as before."""
    for n, row in enumerate(('requires_flag = ["flood", 1]', "requires_flag_clear = [12200]", 'later = "flood"', 'later = [{ requires_flag = ["flood"], to = [1] }]', "later = [3]")):
        got = _town(tmp_path / str(n), start=LANE + f'[[gateway]]\nname = "to_hub"\n{row}\n', hub_dawn="")
        assert any("hub_dawn.to_lane" in g for g in got) and any("to_hub" in g for g in got) and not any("this check stopped" in g for g in got), got
    got = _town(tmp_path / "one", start=(HUB + LANE).replace("[[gateway]]", "[gateway]", 1).split("[[gateway]]")[0])                         # one table is one row
    assert not any("this check stopped" in g for g in got) and any("lane_flood: these doors do not lead here yet" in g for g in got), got


def test_files_that_name_no_flag_but_by_its_number(tmp_path):
    """No [[flag]] row in any room: the plan says which number is which, and the beats set the flags by their names."""
    out = {}
    for key, body in {**RIGHT, "hub": LANE + _door("drop", gate="requires_flag = 12202\n")}.items():
        out |= _room(key, body.replace('"flood"', "12200").replace('"dawn"', "12201"), field=f"id = {IDS[key]}")
    assert [str(f) for f in _files(out, TOWN)(tmp_path) if f.level != "note"] == []
    out |= _room("start", (HUB + LANE).replace('"flood"', "12201").replace('"dawn"', "12201"), field="id = 32000")
    assert any("the door to_hub leads to hub in zt_start.field.toml when the plan has it lead to hub_flood" in f.text or "hub_flood: these doors do not lead here yet" in str(f)
               for f in _files(out, TOWN)(tmp_path / "x"))


def test_two_rooms_have_a_rope_each(tmp_path):
    """A flag in a room's own block is that room's, and its later state's, whatever another room calls by the same name."""
    hub, lane = OWN.format(12008) + LANE, OWN.format(12016) + HUB
    assert _town(tmp_path, hub=hub, hub_flood=hub, lane=lane, lane_flood=lane) == []


# --------------------------------------------------------------------------- who sets a flag
@pytest.mark.parametrize("pull,opens", [('zone = [[0, 0], [9, 0], [9, 9], [0, 9]]', True), ('[[choice]]\noptions = [{ text = "Pull", mechanism = "lever" }]', True),
                                        ('[ate]\noptions = [{ text = "Pull", mechanism = "lever" }]', True), ('[[cutscene]]\nsteps = [{ mechanism = "lever" }]', True),
                                        ('[[cutscene]]\nsteps = [{ mechanism = "other" }]', False), ("", False), ('[[cutscene]]\nsteps = [{ mechanism = ["lever"] }]', False),
                                        ('[[cutscene]]\nset_flags = [{ flag = "rope", value = 0 }]\nsteps = []', False), ('[[cutscene]]\nflag = "rope"\nsteps = []', True)])
def test_a_door_behind_a_lever(tmp_path, pull, opens):
    """A lever sets its flag when something pulls it: a spot of its own, a menu row, a scene. One that nothing pulls only shows what another row has set."""
    files = {"start": OWN.format(12000) + HUB + LANE + f'[[mechanism]]\nname = "lever"\nflag = "rope"\n{pull}\n', "hub": OWN.format(12000) + LANE + _door("drop", gate='requires_flag = "rope"\n')}
    never = [g for g in _town(tmp_path, **files) if "it never opens" in g]
    assert never == [] if opens else len(never) == 1 and "hub: the door drop waits for rope, and no beat, no scene and no room's file sets that" in never[0], never
    assert not any("it never opens" in g for g in _town(tmp_path / "half", **files, hub_dream=None))              # the lever may stand in the room that is still to come


def test_who_else_sets_the_flag(tmp_path):
    """The plan's beat floods the hub from the cave. A scene of the same id elsewhere, or another room's file, says otherwise; the hub that the dawn turns may say it too."""
    beats = [(1, "start", 'sets = "arrived"'), (2, "cave", 'sets = ["flood"]'), (3, "hub_flood", 'sets = ["dawn"]'), (4, "hub_dawn")]
    for n, (sid, warned) in enumerate((("S01", True), ("S02", False), ("S02, second half", False))):               # an id the plan does not have is no other beat
        got = _told(tmp_path / str(n), beats, [(sid, "start", ["flood"])])[1]
        assert any("the scene S01 of story.toml sets it too" in g for g in got) == warned and any("sets it too" in g for g in got) == warned, got
    dawn = '[[cutscene]]\nset_flags = [{ flag = "dawn" }]\nthen_warp = 32004\nthen_entrance = 1\nsteps = []\n'
    assert _town(tmp_path / "here", hub_flood=LANE + dawn) == []
    assert any("flag dawn: is set by the beat S03 (hub_flood), says the plan, and zt_lane_flood.field.toml sets it too" in g for g in _town(tmp_path / "there", lane_flood=HUB + dawn))


@pytest.mark.parametrize("bed,said", [
    ('set_flag = ["dawn", 1]', True), ('set_flags = [{ flag = "dawn" }, { flag = "flood", value = 0 }]', False),
    ('mechanism = "sluice"', False), ('set_flag = ["arrived", 1]', None)])
def test_a_bed_that_forgets_to_end_the_night(tmp_path, bed, said):
    """The dawn's beat sets one flag and clears another; the row that plays it sets the first alone. The way it leads is right, and what is missing is the other flag. Before a file
    does its part of the beat, and while rooms are missing, nobody can say."""
    text = TOWN.replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), _beat(3, "hub_flood", 'sets = ["dawn"]', 'clears = ["flood"]'))
    sluice = '[[mechanism]]\nname = "sluice"\nmode = "toggle"\nflag = "flood"\n'
    row = f'[[choice]]\noptions = [{{ text = "Sleep", warp = 32004, entrance = 1, {bed} }}]\n' + (sluice if "sluice" in bed else "")
    got = _town(tmp_path, text, hub_flood=LANE + row, cave=None)
    assert any("flag flood: the beat S03 (hub_flood) clears it, says the plan, and no room's file does: it stays set for good" in g for g in got) == bool(said), got
    assert said is None or not any("Sleep" in g for g in got if "sluice" not in bed), got
    down = _town(tmp_path / "down", text, hub_flood=LANE + row.replace("32004", "32002"), cave=None)            # into the lane, which is dry again by the plan
    assert said is None or not any("Sleep" in g for g in down if "sluice" not in bed), down
    once = _town(tmp_path / "once", text, hub_flood=LANE + row + '[[mechanism]]\nname = "gate"\nflag = "flood"\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n')
    assert any("no room's file does" in g for g in once) == (said is not False), once                           # one that is pulled once sets its flag and never clears it
    flood = '[[cutscene]]\nset_flags = [{ flag = "flood" }]\nthen_warp = 32005\nthen_entrance = 1\nsteps = []\n'
    for n, (cave, asked) in enumerate(((flood, said is not False), ("", bool(said)))):                          # with every file there, it is asked as soon as one sets the flood
        assert any("no room's file does" in g for g in _town(tmp_path / f"all{n}", text, hub_flood=LANE + row, cave=cave)) == asked


def test_a_flag_cleared_by_its_bare_number(tmp_path):
    """The plan gives the flag no number. One file does, and another clears it by that number alone."""
    text = TOWN.replace('sets = ["flood"]', 'sets = ["flood", "wet"]').replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), _beat(3, "hub_flood", 'sets = ["dawn"]', 'clears = ["wet"]'))
    wet, dawn = '[[flag]]\nname = "wet"\nindex = 12030\n[[on_entry]]\nset_flags = [{ flag = "wet" }]\n', '[[on_entry]]\nset_flags = [{ flag = "dawn" }]\n'
    for n, (more, said) in enumerate((("[[on_entry]]\nset_flags = [{ flag = 12030, value = 0 }]\n", False), ("", True))):
        assert any("flag wet: the beat S03 (hub_flood) clears it" in g for g in _town(tmp_path / str(n), text, cave=wet, hub_flood=LANE + dawn + more)) == said


def test_a_scene_that_stayed_behind(tmp_path):
    """The dawn's beat has moved into the hub of the flood, and its scene still stands in the old hub's file. A copy in both is no fault: the page asks for it."""
    dawn = '[[cutscene]]\nset_flags = [{ flag = "dawn" }]\nsteps = []\n'
    for n, (files, said) in enumerate((({"hub": LANE + dawn}, True), ({"hub": LANE + dawn, "hub_flood": LANE + dawn}, False), ({"hub": LANE + dawn, "hub_flood": None}, False), ({"lane": HUB + dawn}, False))):
        got = _town(tmp_path / str(n), **files)
        assert any("flag dawn: is set in hub_flood, says the plan, and zt_hub.field.toml sets it instead" in g for g in got) == said, got


def test_a_behaviors_own_flags_are_not_the_storys(tmp_path):
    raid = '[behavior]\npublic_flags = ["flood"]\n[[behavior.unit]]\nnpc = "Moss"\n[[behavior.unit.branch]]\nwhen = [{ flag = "flood" }]\n'
    got = _town(tmp_path, lane=HUB + raid + "do = { hold = true }\n")
    assert not any("sets it too" in g for g in got), got
    after = _town(tmp_path / "after", lane=HUB + raid + 'do = { battle = 100, after = { set_flags = [{ flag = 12200 }] } }\n')
    assert any("flag flood: is set by the beat S02 (cave), says the plan, and zt_lane.field.toml sets it too" in g for g in after), after


# --------------------------------------------------------------------------- doorways to a later room, and rooms behind one
HOLE = TOWN.replace('exits = { to_start = ["start", 2], to_hub = ["hub", 2] }', 'exits = { to_start = ["start", 2], to_hub = ["hub", 2], hole = ["hub_dawn", 7] }')


@pytest.mark.parametrize("gate,fine", [('requires_flag = "dawn"\n', True), ("requires_flag = 12201\n", True), ("", False), ('requires_flag = "flood"\n', False),
                                       ('requires_flag = "rope"\n', True), ("blocked = true\n", True)])
def test_a_doorway_that_opens_late(tmp_path, gate, fine):
    """The lane's hole leads to the hub of the dawn. The lane of the flood has it too, and that is where it must not stand open. A gate that waits for
    something no beat sets may wait long enough: nobody can tell."""
    got = _town(tmp_path, HOLE, lane=HUB + _door("hole", gate='requires_flag = "dawn"\n'), lane_flood=OWN.format(12056) + HUB + _door("hole", gate=gate),
                cave=OWN.format(12056) + '[[chest]]\nitem = "potion"\nflag = "rope"\n')
    assert [g for g in got if "hole" in g] == [] if fine else any(g.startswith("error: lane_flood: the door hole is open while dawn is not set, and leads to hub_dawn") for g in got), got


def test_a_stair_inside_the_room_turns_with_it(tmp_path):
    """Up to the gallery and down again is a door from the hub to the hub. In the flood it must not lead back to the dry one."""
    text = TOWN.replace('drop = ["cave", 1] }', 'drop = ["cave", 1], up = ["hub", 5] }')
    up = _door("up", ("flood", "hub_flood"), ("dawn", "hub_dawn"))
    assert _town(tmp_path / "0", text, hub=LANE + up, hub_flood=LANE + up, hub_dawn=LANE + up) == []
    got = _town(tmp_path / "1", text, hub=LANE + up)
    assert any("hub_flood.up" in g for g in got) and any("hub_dawn.up" in g for g in got), got
    assert {g["name"]: len(g["later"]) for g in registry.tomllib.loads(scaffold.field_toml(_load(tmp_path / "2", text), "hub_flood"))["gateway"]} == {"to_lane": 1, "up": 2}


def test_rooms_writes_a_late_doorway_shut(tmp_path):
    z = _load(tmp_path, HOLE)
    rows = {k: {g["name"]: g for g in registry.tomllib.loads(scaffold.field_toml(z, k)).get("gateway", [])} for k in z.rooms}
    assert rows["lane"]["hole"] == {"name": "hole", "requires_flag": "dawn"} == rows["lane_flood"]["hole"]
    assert rows["start"]["to_hub"]["later"] == [{"requires_flag": "flood", "to": 32005}, {"requires_flag": "dawn", "to": 32004}] and rows["lane_flood"]["to_hub"] == rows["start"]["to_hub"]
    assert [f["name"] for f in registry.tomllib.loads(scaffold.field_toml(z, "lane"))["flag"]] == ["flood", "dawn"] and "cave" not in rows["hub_flood"]
    twice = _load(tmp_path / "twice", HOLE.replace('hole = ["hub_dawn", 7]', 'hole = ["hub_flood", 7]'))
    assert registry.tomllib.loads(scaffold.field_toml(twice, "lane"))["gateway"][1] == {"name": "hole", "requires_flag": "flood", "later": [{"requires_flag": "dawn", "to": 32004}]}


CELLAR = TOWN.replace(_row("hub_flood", 'from = "flood"', of="hub"), _row("cellar", 'exits = { up = ["hub_flood", 8] }', fid=32008) + _row(
    "hub_flood", 'from = "flood"', 'exits = { to_start = ["start", 1], to_lane = ["lane", 2], drop = ["cave", 1], down = ["cellar", 1] }', 'one_way = ["drop"]', of="hub")).replace(
    _row("hub_dawn", 'from = "dawn"', of="hub"), _row("hub_dawn", 'from = "dawn"', 'exits = { to_start = ["start", 1], to_lane = ["lane", 2], drop = ["cave", 1], down = ["cellar", 1] }', 'one_way = ["drop"]', of="hub"))


LATE = HEAD + _row("start", 'exits = { to_hub = ["hub", 1], hatch = ["cellar", 1] }') + _row("hub", 'exits = { to_start = ["start", 1], stair = ["cellar", 2] }') + _row(
    "cellar", 'exits = { up = ["start", 2], stair = ["hub", 2] }', 'from = "flood"', fid=32008) + _beat(1, "hub", 'sets = ["flood"]') + _beat(2, "cellar") + FLAGS


def test_a_new_room_that_opens_later(tmp_path):
    """The cellar is no later state of anything: its row says from which flag on one gets in, and the doorways wait for that."""
    z = _load(tmp_path, LATE)
    assert [("cellar" in here) for _flags, here in z.walked] == [False, True] and registry.leads(z, "cellar", ()) is None and registry.now(z, "cellar", {"flood"}) == "cellar"
    rows = {k: registry.tomllib.loads(scaffold.field_toml(z, k)).get("gateway", []) for k in z.rooms}
    assert rows == {"start": [{"name": "hatch", "requires_flag": "flood"}], "hub": [{"name": "stair", "requires_flag": "flood"}], "cellar": []}
    ids, shut = [("cellar", 32008)], 'requires_flag = "flood"\n'
    none = dict.fromkeys(("lane", "cave", "hub_dawn", "hub_flood", "hub_dream", "lane_flood"))
    assert _town(tmp_path / "right", LATE, ids, start=_door("hatch", gate=shut), hub=_door("stair", gate=shut), cellar="", **none) == []
    got = _town(tmp_path / "open", LATE, ids, start="", hub=_door("stair", gate=shut), cellar="", **none)
    assert len(got) == 1 and "start: the door hatch is open while flood is not set, and leads to cellar, which is not there then. Put requires_flag" in got[0], got
    tide = '[[cutscene]]\nset_flags = [{ flag = "flood", value = 0 }]\nthen_warp = 32008\nthen_entrance = 1\nsteps = []\n'
    ebb = [g for g in _town(tmp_path / "ebb", LATE, ids, start=_door("hatch", gate=shut) + tide, hub=_door("stair", gate=shut), cellar="", **none) if "leads to cellar" in g]
    assert len(ebb) == 1 and "which is shut by then: this scene itself clears flood, and without that flag nobody comes in" in ebb[0], ebb
    once = _town(tmp_path / "once", LATE, ids, start=_door("hatch", gate=shut + 'set_flags = [{ flag = "flood", value = 0 }]\n'), hub=_door("stair", gate=shut), cellar="", **none)
    assert not any("changes the story's flags" in g for g in once), once                                        # it shuts behind the party: that may be meant
    early = _town(tmp_path / "early", LATE.replace(_beat(1, "hub", 'sets = ["flood"]') + _beat(2, "cellar"), _beat(1, "cellar") + _beat(2, "hub", 'sets = ["flood"]')), ids,
                  start=_door("hatch", gate=shut), hub=_door("stair", gate=shut), cellar="", **none)
    assert len(early) == 1 and "beat S01: plays in cellar, which is there only after flood" in early[0], early
    nobody = _load(tmp_path / "nobody", LATE.replace(_beat(1, "hub", 'sets = ["flood"]') + _beat(2, "cellar"), ""))
    assert nobody.unplaced == ["flood"] and nobody.walked[0][1] == {"start", "hub"} and nobody.walked[1][1] == {"start", "hub", "cellar"}
    dry = _load(tmp_path / "dry", LATE + _row("cellar_dry", 'from = "dawn"', of="cellar", fid=32009))
    assert [registry.now(dry, "cellar", f) for f in ((), {"dawn"}, {"flood"}, {"flood", "dawn"})] == [None, None, "cellar", "cellar_dry"]


def test_a_room_that_only_the_changed_one_leads_to(tmp_path):
    """Nobody is in the cellar before the flood, so its way up needs no gate and no advice."""
    ids = [("cellar", 32008)]
    got = _town(tmp_path, CELLAR, ids, hub_flood=LANE, cellar=_door("up", ("dawn", "hub_dawn")))
    assert got == [] and not any("up" in str(f) for f in _files({}, CELLAR)(tmp_path / "plan") if "cellar" in str(f))
    assert "requires_flag = " not in scaffold.field_toml(_load(tmp_path / "s", CELLAR), "cellar").replace("{ requires_flag", "")
    assert any("hub_dawn: these doors do not lead here yet once dawn is set: cellar.up." in g for g in _town(tmp_path / "x", CELLAR, ids, hub_flood=LANE, cellar=""))


# --------------------------------------------------------------------------- ways back, arrivals, scenes, saves
def test_a_bridge_that_falls_is_no_fault(tmp_path):
    """Both banks come back without it. Nobody can use the old door by then, so it needs no way back and no place to arrive; and what is new may have its number."""
    fallen = TOWN.replace(_row("lane_flood", 'from = "flood"', of="lane"), _row("lane_flood", 'from = "flood"', 'exits = { to_start = ["start", 2] }', of="lane")).replace(
        _row("hub_flood", 'from = "flood"', of="hub"), _row("hub_flood", 'from = "flood"', 'exits = { to_start = ["start", 1], drop = ["cave", 1] }', 'one_way = ["drop"]', of="hub")).replace(
        _row("hub_dawn", 'from = "dawn"', of="hub"), _row("hub_dawn", 'from = "dawn"', 'exits = { to_start = ["start", 1], drop = ["cave", 1] }', 'one_way = ["drop"]', of="hub"))
    z = _load(tmp_path, fallen)
    assert registry.door_problems(z) == [] and registry.later_dead_ends(z) == []
    assert set(registry.incoming(z, "lane_flood")) == {1} and checks._entrances(z, "hub_dawn") == {0, 1}
    there = _load(tmp_path / "there", fallen.replace(_beat(2, "cave", 'sets = ["flood"]'), _beat(2, "lane", 'sets = ["flood"]')))       # it falls while he stands beside it
    assert [(src, ex, to) for src, ex, to, _flags in registry.later_dead_ends(there)] == [("lane", "to_hub", "hub_flood")]
    meant = _load(tmp_path / "meant", fallen.replace(_beat(2, "cave", 'sets = ["flood"]'), _beat(2, "lane", 'sets = ["flood"]')).replace(
        'to_hub = ["hub", 2] }', 'to_hub = ["hub", 2] }\none_way = ["to_hub"]'))
    assert registry.later_dead_ends(meant) == []


def test_a_door_without_a_way_back_is_named_once(tmp_path):
    """The cave never led back to the hub. The plan's own check of the doors says so, and the walk through the story has nothing to add."""
    z = _load(tmp_path, TOWN.replace('one_way = ["drop"]\n', ""))
    assert "hub.drop: cave has no door back to hub" in registry.door_problems(z) and registry.later_dead_ends(z) == []


def test_a_room_that_only_a_scene_enters_replaces_nothing(tmp_path):
    night = TOWN + _row("start_night", 'from = "flood"', "exits = {}", "by_scene = true", of="start", fid=32009) + _beat(5, "start")
    ids = [("start_night", 32009)]
    assert _town(tmp_path, night, ids, start_night="") == []                                       # a beat in the start as it was, after the flood
    assert any("hub_flood: these doors do not lead here yet once flood is set: start.to_hub." in g for g in _town(tmp_path / "1", night, ids, start_night="", start=LANE))
    door = TOWN.replace('to_lane = ["lane", 1] }', 'to_lane = ["lane", 1], asleep = ["hub_dream", 1] }')         # by the number of the door to the hub itself
    assert any("the door asleep is open while flood is not set, and leads to hub_dream" in g for g in _town(tmp_path / "2", door))


@pytest.mark.parametrize("key,body,said", [
    ("cave", "then_warp = 32001\nthen_entrance = 2\nset_flags = [{ flag = \"flood\" }]\nsteps = []", "leads to hub, which is hub_flood by then: write 32005"),
    ("cave", "then_warp = 32001\nthen_entrance = 2\nsteps = [{ set_flag = [\"flood\", 1] }]", "leads to hub, which is hub_flood by then: write 32005"),
    ("cave", "then_warp = 32001\nthen_entrance = 2\nset_flags = [{ flag = \"flood\", value = 0 }]\nsteps = []", None),
    ("cave", "then_warp = 32001\nthen_entrance = 2\nsteps = [{ set_flag = [\"flood\", 0] }]", None),
    ("cave", "then_warp = 32001\nthen_entrance = 2\nrequires_flag = \"dawn\"\nsteps = []", "leads to hub, which is hub_dawn by then: write 32004"),
    ("cave", "then_warp = 32005\nthen_entrance = 2\nset_flags = [{ flag = \"flood\" }]\nsteps = []", None),
    ("cave", "then_warp = 32001\nthen_entrance = 2\nsteps = []", None),                            # it may play before the flood
    ("hub_dawn", "then_warp = 32002\nthen_entrance = 1\nsteps = []", "leads to lane, which is lane_flood by then: write 32007"),
    ("lane", "then_warp = 32005\nthen_entrance = 2\nsteps = []", "leads to hub_flood, which is not there before flood is set. Let the scene set it (set_flags), or write 32001"),
    ("lane", "then_warp = 32006\nthen_entrance = 0\nsteps = []", "leads to hub_dream, which is not there before flood is set"),
    ("hub_flood", "then_warp = 32004\nsteps = []", None), ("hub_flood", "then_warp = 32007\nsteps = []", "leads to lane_flood and does not say where"),
    ("hub_flood", "then_warp = 32006\nsteps = []", "leads to hub_dream and does not say where"),   # the dream has none of the hub's arrivals
    ("start", "then_warp = 31999\nsteps = []", "leads to 31999, and no room has that id"), ("start", "then_warp = 100\nsteps = []", None), ("start", "then_warp = [32001]\nsteps = []", None)])
def test_where_a_scene_leads(tmp_path, key, body, said):
    got = [g for g in _town(tmp_path, **{key: RIGHT[key] + f"[[cutscene]]\n{body}\n"}) if " leads to " in g]
    assert (len(got) == 1 and said in got[0]) if said else got == [], got


@pytest.mark.parametrize("body,said", [
    ('[[choice]]\noptions = [{ text = "Down", warp = 32002, entrance = 1 }]', "the menu row 'Down' of zt_start.field.toml leads to lane, which is lane_flood for part of the time. Give the menu a row for each"),
    ('[[choice]]\noptions = [{ text = "Down", warp = 32002, entrance = 1, requires_flag_clear = "flood" }, { text = "Down", warp = 32007, entrance = 1, requires_flag = "flood" }]', None),
    ('[[choice]]\noptions = [{ text = "Down", warp = 32007, entrance = 1 }]', "which is not there before flood is set. Show the row from then on (requires_flag = \"flood\")"),
    ('[[choice]]\noptions = [{ text = "Open", warp = 32007, entrance = 1, set_flag = ["flood", 1] }]', None),               # it brings the flood itself
    ('[[choice]]\noptions = [{ text = "Open", warp = 32007, entrance = 1, mechanism = "sluice" }]\n[[mechanism]]\nname = "sluice"\nflag = "flood"', None),
    ('[[ladder]]\ntop_action = "field"\ntop_field = 32002\ntop_entrance = 1', "a ladder of zt_start.field.toml leads to lane, which is lane_flood later on. A ladder has no story flag"),
    ('[[ladder]]\ntop_action = "field"\ntop_field = 32003\ntop_entrance = 1', None), ('[[ladder]]\ntop_action = "field"\ntop_field = 32003', None),
    ('[[platform]]\nwarp_to = 32001\nwarp_entrance = 1', "a lift of zt_start.field.toml leads to hub, which is hub_flood or hub_dawn later on"),
    ('[[platform]]\nwarp_to = 32004\nwarp_entrance = 1', "leads to hub_dawn, which is not there before dawn is set. A lift has no story flag"),
    ('[[platform]]\nwarp_to = 32003\nwarp_entrance = 6', "by entrance 6, which no door uses"), ('[[platform]]\nwarp_to = 31999', "no room has that id")])
def test_a_way_that_can_be_used_the_whole_time(tmp_path, body, said):
    """A scene plays once, at a moment nobody knows. A menu row, a ladder and a lift are there all the time, so they have to be right all the time."""
    got = [g for g in _town(tmp_path, start=RIGHT["start"] + body + "\n") if " leads to " in g]
    assert (len(got) == 1 and said in got[0]) if said else got == [], got


def test_a_menu_row_leads_somewhere_too(tmp_path):
    for n, table in enumerate(("[[choice]]", "[ate]")):
        for m, (row, said) in enumerate((("warp = 32003", "leads to cave and does not say where"), ("warp = 32003, entrance = 5", "by entrance 5, which no door uses"),
                                         ("warp = 32003, entrance = 1", None), ("warp = 32003, entrance = 0", None), ("warp = 31999, entrance = 1", "no room has that id"),
                                         ("warp = 32002, entrance = 1, requires_flag = \"flood\"", "leads to lane, which is lane_flood by then"))):
            got = [g for g in _town(tmp_path / f"{n}{m}", start=RIGHT["start"] + f'{table}\noptions = [{{ text = "a", {row} }}]\n') if ("the menu row 'a'", "the [ate] row 'a'")[n] in g]
            assert (len(got) == 1 and said in got[0]) if said else got == [], got
    others = [registry.load(_zone(tmp_path, HEAD.replace('"ZT"', '"OO"').replace('"start"', '"a"') + _row("a", fid=31999), "other"))]
    z = registry.load(tmp_path / "02" / "studies" / "try-zone")
    z.file("start", "toml").write_text(z.file("start", "toml").read_text(encoding="utf-8").replace("warp = 32003, entrance = 1", "warp = 31999"), encoding="utf-8")
    assert not any("31999" in f.text for f in checks.run(z, live={}, others=others, repo=tmp_path / "02")) and any("31999" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path / "02"))
    z.file("start", "toml").write_text(_room("start", "[[gateway]]\nto = 31999\nentrance = 1\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n").popitem()[1], encoding="utf-8")
    assert not any("31999" in f.text for f in checks.run(z, live={}, others=others, repo=tmp_path / "02")) and any("31999" in f.text for f in checks.run(z, live={}, others=[], repo=tmp_path / "02"))


def test_a_scene_that_is_only_watched(tmp_path):
    """An [ate] row and a gateway with ate = true show a scene in another room and come back. So they may show a room that nobody can enter yet, and they take nobody there;
    what they show must still be what the room is by then."""
    ids, none = [("cellar", 32008)], dict.fromkeys(("lane", "cave", "hub_dawn", "hub_flood", "hub_dream", "lane_flood"))
    shut = {"start": _door("hatch", gate='requires_flag = "flood"\n'), "hub": _door("stair", gate='requires_flag = "flood"\n'), "cellar": ""}
    for n, (row, said) in enumerate((('[ate]\noptions = [{ text = "Below", warp = 32008, entrance = 1 }]\n', None), ("[[gateway]]\nto = 32008\nate = true\nzone = [[0, 0], [9, 0], [9, 9], [0, 9]]\n", None),
                                     ('[[choice]]\noptions = [{ text = "Below", warp = 32008, entrance = 1 }]\n', "leads to cellar, which is not there before flood is set"))):
        got = [g for g in _town(tmp_path / str(n), LATE, ids, **{**shut, "start": shut["start"] + row}, **none) if "Below" in g or "32008" in g]
        assert (len(got) == 1 and said in got[0]) if said else got == [], got
    lane = _door("to_lane", ("flood", "lane_flood"), gate='requires_flag_clear = "flood"\n')
    seen = _town(tmp_path / "seen", start=HUB + lane + '[ate]\noptions = [{ text = "Meanwhile", warp = 32007, entrance = 1, requires_flag = "flood" }]\n', hub_flood=lane, hub_dawn=lane, lane_flood="")
    assert len(seen) == 1 and "lane_flood: nobody gets into this room" in seen[0], seen                         # so its doors lead nobody wrong
    old = [g for g in _town(tmp_path / "old", start=HUB + LANE + '[ate]\noptions = [{ text = "Meanwhile", warp = 32002, entrance = 1 }]\n') if "Meanwhile" in g]
    assert len(old) == 1 and "the [ate] row 'Meanwhile' of zt_start.field.toml leads to lane, which is lane_flood for part of the time" in old[0], old


@pytest.mark.parametrize("was,own,warned", [('requires_flag = "dawn"\n', None, True), ('requires_flag = "dawn"\n', 'requires_flag = "dawn"\n', False), ('requires_flag = "arrived"\n', None, False),
                                            ('requires_flag = "rope"\n', None, True), ('requires_flag_clear = "flood"\n', None, True), ('requires_flag_clear = "dawn"\n', None, True), ("blocked = true\n", None, False)])
def test_a_gate_that_the_changed_room_forgot(tmp_path, was, own, warned):
    """A later room has the old room's doors, not their gates: those stand in the old room's file."""
    got = _town(tmp_path, hub=OWN.format(12008) + LANE + _door("drop", gate=was), hub_flood=LANE + ("" if own is None else _door("drop", gate=own)), hub_dawn=LANE + _door("drop", gate="blocked = true\n"))
    assert any("hub_flood: the door drop stands open here, and zt_hub.field.toml shuts it" in g for g in got) == warned, got


@pytest.mark.parametrize("saves,said", [(("hub",), None), (("hub_dawn",), "no save is there by then: hub_dawn comes later"), (("hub_flood",), None), (("hub", "hub_dawn"), "no save is there by then: hub, hub_dawn come later"),
                                        (("lane",), "no save is there by then"), ((), "no save anywhere")])
def test_a_save_counts_when_it_is_there(tmp_path, saves, said):
    """The boss waits in the cave after the flood (or, for the first row, before it)."""
    text = TOWN.replace("save = true\n", "").replace('fights = "set"', 'fights = "boss"')
    if saves != ("hub",):
        text = text.replace(_beat(2, "cave", 'sets = ["flood"]'), _beat(2, "start", 'sets = ["flood"]') + _beat(6, "cave"))
    for k in saves:
        text = text.replace(f"id = {IDS[k]}\n", f"id = {IDS[k]}\nsave = true\n")
    got = [str(f) for f in _files({}, text)(tmp_path) if "a boss" in f.text and f.level != "note"]
    assert (len(got) == 1 and said in got[0]) if said else got == [], got


def test_the_save_next_door_is_gone_by_the_second_visit(tmp_path):
    """The boss is seen before he is known, so two beats play in his room. The hub beside it loses its save in the flood; the start, two doors off, keeps one."""
    text = TOWN.replace('fights = "set"', 'fights = "boss"').replace(_beat(4, "hub_dawn"), "").replace(_beat(2, "cave", 'sets = ["flood"]') + _beat(3, "hub_flood", 'sets = ["dawn"]'), "").replace(
        _beat(2, "cave", 'sets = ["flood"]'), "").replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), "")
    beats = _beat(2, "cave") + _beat(3, "start", 'sets = ["flood"]')
    for n, (more, saves, said) in enumerate(((_beat(4, "cave"), "start", "at one of the beats here (flood set) the nearest save is 2 doors away (start): right only if the fight is another beat"),
                                              (_beat(4, "cave") + _beat(5, "start", 'sets = ["dawn"]') + _beat(6, "cave"), "start", "at one of the beats here (flood and dawn set) the nearest save"),
                                              (_beat(4, "cave"), "hub_flood", None), ("", "start", None))):
        z = text.replace("[[flag]]", beats + more + "[[flag]]", 1).replace(f"id = {IDS[saves]}\n", f"id = {IDS[saves]}\nsave = true\n")
        got = [f.text for f in _files({}, z)(tmp_path / str(n)) if "a boss" in f.text]
        assert (len(got) == 1 and said in got[0]) if said else got == [], got


def test_the_boss_waits_in_the_first_room_come_back_by_night(tmp_path):
    """The party set out from this very room, so the save next door lies on its way and not behind the fight."""
    text = TOWN.replace("save = true\n", "").replace("id = 32004\n", "id = 32004\nsave = true\n").replace(FLAGS, "") + _row(
        "start_night", 'from = "flood"', 'fights = "boss"', of="start", fid=32009) + _beat(5, "start_night") + FLAGS
    assert [str(f) for f in _files({}, text)(tmp_path) if "a boss" in f.text] == []


def test_a_save_that_a_night_took_away_is_there_again(tmp_path):
    text = TOWN.replace('fights = "set"', 'fights = "boss"').replace(_beat(2, "cave", 'sets = ["flood"]') + _beat(3, "hub_flood", 'sets = ["dawn"]') + _beat(4, "hub_dawn"), "").replace(
        _beat(2, "cave", 'sets = ["flood"]'), "").replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), "").replace(_beat(4, "hub_dawn"), "")
    for n, (over, said) in enumerate((('clears = ["flood"]', False), ("", True))):
        z = text.replace("[[flag]]", _beat(2, "start", 'sets = ["flood"]') + _beat(3, "hub_flood", over) + _beat(4, "cave") + "[[flag]]", 1)
        assert any("no save is there by then" in f.text for f in _files({}, z)(tmp_path / str(n))) == said


def test_a_beat_in_a_room_that_only_a_scene_enters(tmp_path):
    """The dream of the flooded hub is there beside the flooded hub itself, until the dawn comes. And no door waits for a flag that only a dream has."""
    during, after = (TOWN.replace(_beat(n, room, *more), _beat(6, "hub_dream") * (n == 3) + _beat(n, room, *more) + _beat(6, "hub_dream") * (n == 4))
                     for n, room, more in ((3, "hub_flood", ['sets = ["dawn"]']), (4, "hub_dawn", [])))
    assert _town(tmp_path, during) == []
    assert [g for g in _town(tmp_path / "after", after) if "beat S06: plays in hub_dream, which has been hub_dawn since dawn was set" not in g] == []
    asleep = TOWN.replace(DREAM, DREAM.replace('"flood"', '"asleep"')).replace(_beat(4, "hub_dawn"), _beat(4, "hub_dawn", 'sets = ["asleep"]') + _beat(5, "hub_dream"))
    assert _town(tmp_path / "asleep", asleep) == []
    assert any("flag asleep: has no number yet" in g for g in _town(tmp_path / "door", asleep.replace("by_scene = true\n", "")))


def test_doors_back_from_a_room_that_a_scene_enters(tmp_path):
    """A night of the lane that a scene brings and the player leaves on foot: the doors of the others lead into the lane as it was, unless they are shut for that time."""
    night = _row("lane_night", 'from = "arrived"', 'exits = { to_start = ["start", 2] }', "by_scene = true", of="lane", fid=32009)
    shut = _door("to_lane", ("flood", "lane_flood"), gate='requires_flag_clear = "arrived"\n')
    for n, (hub, named) in enumerate(((LANE, "start.to_lane (until flood is set), hub.to_lane"), (shut, "start.to_lane (until flood is set)"))):
        out = {}
        for key, body in {**RIGHT, "hub": hub, "lane_night": ""}.items():
            out |= _room(key, FLAGS + body, field=f"id = {IDS.get(key, 32009)}")
        got = [f.text for f in _files(out, TOWN + night)(tmp_path / str(n)) if "the player can walk out of it" in f.text]
        assert len(got) == 1 and f"these doors lead back into lane as it was: {named}. Shut them for that time, or" in got[0], got
        assert "A row takes one flag: the time between two changes needs one of its own" in got[0], got
    shed = TOWN + night.replace('exits = { to_start = ["start", 2] }', 'exits = { to_start = ["start", 2], to_shed = ["shed", 1] }') + _row("shed", 'exits = { out = ["lane", 4] }', fid=32010)
    got = [f.text for f in _files({}, shed)(tmp_path / "shed") if "the player can walk out of it" in f.text]
    assert len(got) == 1 and ", shed.out. Shut them for that time" in got[0] and "(not the only way out of a room, or the party is locked in: shut lane_night's own door into it instead, to_shed)" in got[0], got


def test_until_when_a_door_leads_into_the_old_light(tmp_path):
    """The flooded hub is dark. The lane beside it floods later in this town and is dark then too, so that door is to be shut until then, and the one to the start for good."""
    text = TOWN.replace('key = "start"', 'key = "start"\nlight = "noon"').replace('key = "lane"', 'key = "lane"\nlight = "noon"').replace('key = "hub"', 'key = "hub"\nlight = "noon"').replace(
        'key = "hub_flood"', 'key = "hub_flood"\nlight = "night"').replace('key = "lane_flood"', 'key = "lane_flood"\nlight = "night"').replace('from = "flood"', 'from = "tide"', 2 - 1)
    text = text.replace(_row("lane_flood", 'from = "flood"', of="lane").replace('key = "lane_flood"', 'key = "lane_flood"\nlight = "night"'),
                        _row("lane_flood", 'from = "arrived"', of="lane").replace('key = "lane_flood"', 'key = "lane_flood"\nlight = "night"'))
    beats = _beat(1, "start") + _beat(2, "cave", 'sets = ["tide", "flood"]') + _beat(3, "hub_flood", 'sets = ["arrived"]') + _beat(4, "hub_flood")
    text = text[:text.index("[[beat]]")] + beats + FLAGS
    got = [f.text for f in _files({}, text)(tmp_path) if "its light is night" in f.text and "to_start" in f.text]
    assert any("to_start (start), to_lane (lane, until arrived is set). Shut them for that time" in g and "Until a flag: name the later room in this room's exits" in g for g in got), got


# --------------------------------------------------------------------------- can the party go on?
@pytest.mark.parametrize("files,said", [
    ({}, None), ({"hub_flood": _door("to_start", gate="blocked = true\n") + _door("to_lane", ("flood", "lane_flood"), gate="blocked = true\n") + _door("drop", gate="blocked = true\n")},
                 "beat S04: plays in lane_flood, and nobody can get there from where the story is before it (hub_flood)"),
    ({"hub_flood": _door("to_start", gate="blocked = true\n") + _door("to_lane", ("flood", "lane_flood"), gate='requires_flag = "rope"\n') + _door("drop", gate="blocked = true\n"),
      "cave": OWN.format(12024) + '[[chest]]\nitem = "potion"\nflag = "rope"\n'}, None),                      # a chest's flag: nobody can tell
    ({"hub_flood": _door("to_start", gate="blocked = true\n") + _door("to_lane", gate="blocked = true\n") + _door("drop", gate="blocked = true\n")
      + '[[cutscene]]\nthen_warp = 32007\nthen_entrance = 2\nsteps = []\n'}, None),                             # a scene takes the party on
    ({"hub_flood": "", "lane": None, "start": _door("to_hub", gate="blocked = true\n") + _door("to_lane", gate="blocked = true\n")}, None),      # one room has no file yet
    ({"start": _door("to_hub", gate="blocked = true\n") + _door("to_lane", gate="blocked = true\n")}, "beat S02: plays in cave, and nobody can get there from where the story is before it (start)")])
def test_the_way_to_the_next_beat(tmp_path, files, said):
    """Doors are shut for a time and left shut. The walk through the story puts the party into the next beat's room all the same; this asks how it gets there."""
    beats = "\n".join([_beat(1, "start", 'sets = "arrived"'), _beat(2, "cave", 'sets = ["flood"]'), _beat(3, "hub_flood"), _beat(4, "lane_flood"), _beat(5, "hub_dream")])
    text = TOWN[:TOWN.index("[[beat]]")] + beats + FLAGS
    got = [g for g in _town(tmp_path, text, **files) if "nobody can get there" in g]
    assert (got and said in got[0]) if said else got == [], got


def test_a_party_that_is_carried_on(tmp_path):
    """The flood comes in the cave, and its scene ends in the flooded lane, from which no door leads back: the next beat there is reached, one in the start is not."""
    lane = _row("lane_flood", 'from = "flood"', "exits = {}", of="lane")
    scene = '[[cutscene]]\nset_flags = [{ flag = "flood" }]\nthen_warp = 32007\nthen_entrance = 1\nsteps = []\n'
    for n, room in enumerate(("lane_flood", "start")):
        text = TOWN[:TOWN.index("[[beat]]")].replace(_row("lane_flood", 'from = "flood"', of="lane"), lane) + _beat(1, "start") + _beat(2, "cave", 'sets = ["flood"]') + _beat(3, room) + FLAGS
        got = [g for g in _town(tmp_path / str(n), text, cave=scene) if "nobody can get there" in g]
        assert (got == []) if not n else len(got) == 1 and "beat S03: plays in start, and nobody can get there from where the story is before it (lane_flood)" in got[0], got


# --------------------------------------------------------------------------- one story for all the checks
def test_the_beats_and_the_doors_have_one_answer(tmp_path):
    """The flood comes, the dawn, and the flood once more: every door to the hub leads to the hub of the dawn, so a beat there is right and one in the flooded hub is not."""
    text = TOWN.replace(_beat(3, "hub_flood", 'sets = ["dawn"]') + _beat(4, "hub_dawn"), "").replace(_beat(3, "hub_flood", 'sets = ["dawn"]'), "").replace(_beat(4, "hub_dawn"), "")
    beats = _beat(3, "hub_flood", 'sets = ["dawn"]', 'clears = ["flood"]') + _beat(4, "start", 'sets = ["flood"]')
    for n, (room, said) in enumerate((("hub_dawn", False), ("hub_flood", True))):
        got = _town(tmp_path / str(n), text.replace("[[flag]]", beats + _beat(5, room) + "[[flag]]", 1))
        assert any(f"beat S05: plays in {room}, which has been hub_dawn since dawn was set" in g for g in got) == said, got


def test_a_message_that_was_followed_is_gone(tmp_path):
    """Shutting the doors is an answer to three of them: a way that has no way back by then, a room that shows a change, and rooms of another hour."""
    fallen = TOWN.replace(_row("hub_flood", 'from = "flood"', of="hub"), _row("hub_flood", 'from = "flood"', 'exits = { to_start = ["start", 1] }', of="hub")).replace(
        _row("hub_dawn", 'from = "dawn"', of="hub"), _row("hub_dawn", 'from = "dawn"', 'exits = { to_start = ["start", 1] }', of="hub")).replace(
        'key = "start"', 'key = "start"\nlight = "noon"').replace('key = "lane"', 'key = "lane"\nlight = "noon"') + '[[pair]]\nrooms = ["lane", "hub"]\nwhat = "the square"\nfirst = "hub"\n'
    fallen = fallen.replace(_row("lane_flood", 'from = "flood"', of="lane"), _row("lane_night", 'from = "arrived"', 'light = "night"', of="lane", fid=32009))
    ids, gone = [("lane_night", 32009)], {"lane_flood": None, "hub_dream": ""}
    lane, shut = _door("to_lane", ("arrived", 32009)), 'requires_flag_clear = "flood"\n'
    base = {"start": HUB + lane, "hub": lane, "hub_flood": "", "hub_dawn": "", "lane": HUB, "lane_night": HUB, **gone}
    said = ("lane_night.to_hub: hub_flood, where it leads once flood is set, has no door back to lane_night", "and lane shows it and does not change")
    got = _town(tmp_path / "0", fallen, ids, **base)
    assert all(any(w in g for g in got) for w in said), got
    got = _town(tmp_path / "1", fallen, ids, **{**base, "start": HUB + _door("to_lane", ("arrived", 32009), gate=shut), "lane_night": HUB + _door("to_start", gate="blocked = true\n")})
    assert not any(w in g for w in said for g in got), got
    got = _town(tmp_path / "2", fallen, ids, **{**base, "lane_night": _door("to_hub", ("flood", "hub_flood"), ("dawn", "hub_dawn"), gate=shut)})
    assert not any(said[0] in g for g in got) and any(said[1] in g for g in got), got                  # the lane still shows the hub

    def hours(**files):
        z = registry.load(tmp_path / "0" / "studies" / "try-zone")
        for key, body in files.items():
            z.file(key, "toml").write_text(_room(key if key in IDS else "lane", FLAGS + body, field=f"id = {dict(ids).get(key) or IDS[key]}").popitem()[1], encoding="utf-8")
        return [f.text for f in checks.run(z, live={}, others=[], repo=tmp_path / "0") if "its light is night" in f.text]
    assert "to_start (start)" in hours()[0] and hours(lane_night=HUB + _door("to_start", gate="blocked = true\n")) == []


def test_a_script_that_is_not_utf8_hides_nothing(tmp_path):
    z = _load(tmp_path)
    (z.dir / "story.toml").write_bytes("# the hub\u2019s\n".encode("cp1252"))
    got = [str(f) for f in checks.run(z, live={}, others=[], repo=tmp_path)]
    assert any(g.startswith("error: story.toml: cannot be read: ") and "codec can't decode" in g for g in got) and len(got) > 3
    with pytest.raises(registry.ZoneError, match="codec can't decode"):
        (z.dir / "zone.toml").write_bytes("# the hub\u2019s\n".encode("cp1252"))
        registry.load(z.dir)


# --------------------------------------------------------------------------- what is written into a room's file
def test_a_door_that_is_switched_off_can_be_switched_on(tmp_path):
    """One flag has no number yet. The comment says: a [[flag]] row in zone.toml, and one here. Whoever does that has a file the kit loads."""
    text = TOWN.replace('[[flag]]\nname = "dawn"\nindex = 12201\n', "")
    off = scaffold.field_toml(_load(tmp_path, HOLE.replace('[[flag]]\nname = "dawn"\nindex = 12201\n', "")), "lane")
    assert "So far the doorway stands open" in off and [f["name"] for f in registry.tomllib.loads(off)["flag"]] == ["flood"] and "gateway" not in registry.tomllib.loads(off)
    start = scaffold.field_toml(_load(tmp_path / "x", text), "start")
    assert "this door leads to hub_flood once flood is set, then to hub_dawn once dawn is set, by the same entrance" in start and "So far" not in start
    on = start.replace("\n# [[gateway]]", "\n[[gateway]]").replace('\n# name = "to_hub"', '\nname = "to_hub"').replace("\n# later", "\nlater").replace("\n#     {", "\n    {").replace("\n# ]", "\n]")
    got = _town(tmp_path / "on", text + '[[flag]]\nname = "dawn"\nindex = 12201\n', start=on[on.index("[[flag]]"):] + '[[flag]]\nname = "dawn"\nindex = 12201\n')
    assert not any("start" in g for g in _own(got)), got


def _own(got):
    """Findings but for the flags that ``_town`` writes into every file a second time."""
    return [g for g in got if "duplicate name" not in g]


# --------------------------------------------------------------------------- the campaign file
def test_a_campaign_file_of_a_plan_with_a_room_taken_out(tmp_path):
    """The doors to it are the fault, and each is named once; the file's own check does not stop on them. And its advice names a room that is made."""
    z = _load(tmp_path)
    scaffold.make_rooms(z, ["start", "hub"])
    (z.dir / "zone.toml").write_text(TOWN.replace(_row("cave", 'exits = { out = ["start", 3] }', 'one_way = ["out"]', 'fights = "set"'), "").replace('title = "Town"', 'title = "Townley"'),
                                     encoding="utf-8")
    got = [str(f) for f in checks.run(registry.load(z.dir), live={}, others=[], repo=tmp_path)]
    assert any("hub.drop: leads to an unknown room 'cave'" in g for g in got) and not any("this check stopped" in g for g in got), got
    assert any("campaign.toml: is older than the plan: py tools/zone.py rooms studies/try-zone start writes it again" in g for g in got), got


def test_the_campaign_file_of_a_half_made_town_can_be_linted(tmp_path):
    """The doors already turn to rooms that nobody has made: the kit takes such an id for a slip unless the file says what it is."""
    from ff9mapkit import campaign
    z = _load(tmp_path)
    for keys in (["start"], ["start", "hub", "lane"], None):
        scaffold.make_rooms(z, keys)
        f = z.dir / "campaign.toml"
        errors, _warnings = campaign.lint_campaign(campaign.load_campaign(f), f.parent)
        assert errors == [], errors
        raw, made = registry.read_toml(f), {r["name"] for k, r in z.rooms.items() if z.file(k, "toml").is_file()}
        assert {e["to"] for e in raw.get("edge", [])} <= made and {s["to_real"] for s in raw.get("seam", [])} == {r["id"] for k, r in z.rooms.items() if k in ("hub_flood", "hub_dawn", "lane_flood") and r["name"] not in made}
    ways = {(e["from"], e["to"]) for e in raw["edge"] if e.get("story_conditional")}
    assert ("ZT_START", "ZT_HUB_DAWN") in ways and ("ZT_HUB_DAWN", "ZT_LANE_FLOOD") in ways and ("ZT_LANE", "ZT_HUB_FLOOD") not in ways       # by then nobody is in the old lane


# --------------------------------------------------------------------------- played, not reasoned
def _random_town(rng):
    """(the plan, the script, the story): four places, up to two changes each, and a story that sets and sometimes clears their flags."""
    places, flags = ["start", "b", "c", "d"], ["f1", "f2", "f3"]
    links = {(a, b) for i, a in enumerate(places) for b in places[i + 1:] if rng.random() < 0.6} | {("start", "b"), ("b", "c"), ("c", "d")}
    exits = {p: ", ".join(f'to_{b if p == a else a} = ["{b if p == a else a}", {1 + sorted(x for x in places if (min(x, b if p == a else a), max(x, b if p == a else a)) in links or True).index(p)}]'
                          for a, b in sorted(links) if p in (a, b)) for p in places}
    rows = [_row(p, f"exits = {{ {exits[p]} }}", fid=32000 + n) for n, p in enumerate(places)]
    states = [(p, f) for p in places for f in rng.sample(flags, rng.choice((0, 1, 1, 2)))]
    rng.shuffle(states)
    rows += [_row(f"{p}_{f}", f'from = "{f}"', *(["exits = {}", "by_scene = true"] if rng.random() < 0.15 else []), of=p, fid=32010 + n) for n, (p, f) in enumerate(states)]
    order = rng.sample(flags, 3)
    story = [(rng.choice(places), f, rng.choice(order[:n]) if n and rng.random() < 0.2 else None) for n, f in enumerate(order)]           # what happens: room, sets, clears
    beats, scenes = "", []
    for n, (room, f, off) in enumerate(story, 1):                                        # who tells of it: the plan, the script, or both
        tells = rng.choice(("plan", "plan", "both", "script", "scene")) if off is None else rng.choice(("plan", "both", "script"))
        beats += "" if tells == "scene" else _beat(n, room, *([f'sets = ["{f}"]'] if tells != "script" else []), *([f'clears = ["{off}"]'] if off else []))
        scenes += [(f"S0{n}", room, [f])] if tells != "plan" else []
    return HEAD + "\n".join(rows) + beats + "".join(f'[[flag]]\nname = "{f}"\nindex = {12200 + n}\n' for n, f in enumerate(flags)), _script(*scenes) if scenes else None, story


def _played(z, rows, story):
    """The doors through which the player comes into a room that is not what the place is by then. One step at a time: a beat plays in its room, its flags
    change around him, and he may walk through any door before the next one."""
    def place(p, flags, order):
        there = [r["from"] for r in z.rooms.values() if r.get("state_of") == p and not r.get("by_scene") and r["from"] in flags]
        return f"{p}_{max(there, key=order.index)}" if there else p
    order, flags, wrong = [f for _room_, f, _off in story], set(), set()
    at = {z.entry}
    for b in [*story, None]:
        at |= {b[0]} if b else set()
        at |= {k for k, r in z.rooms.items() if r.get("by_scene") and r["from"] in flags and not any(o.get("state_of") == r["state_of"] and not o.get("by_scene") and o["from"] in flags
                                                                                                   and order.index(o["from"]) > order.index(r["from"]) for o in z.rooms.values())}
        todo = list(at)
        while todo:
            room = todo.pop()
            for ex, (dst, _ent) in z.rooms[room]["exits"].items():
                meant = place(z.base(dst), flags, order)
                into = next((k for f, k in reversed(rows[room].get(ex, [])) if f in flags), dst)
                if into != meant:
                    wrong.add((room, ex))
                if meant not in at:
                    at.add(meant)
                    todo.append(meant)
        if b:
            flags = (flags | {b[1]}) - {b[2]}
            at = {b[0]}
    return wrong


def test_the_check_names_exactly_the_doors_that_lead_wrong(tmp_path):
    named, played = 0, 0
    for seed in range(120):
        rng = random.Random(seed)
        plan, script, story = _random_town(rng)
        z = _load(tmp_path / str(seed), plan)
        if script:
            (z.dir / "story.toml").write_text(script, encoding="utf-8")
        rows = {}
        for key, r in z.rooms.items():
            rows[key] = {}
            for ex, (dst, _ent) in r["exits"].items():
                mine = [(z.rooms[k]["from"], k) for k in registry.turns(z, dst) if rng.random() < 0.8]
                rows[key][ex] = mine[::-1] if rng.random() < 0.15 else mine
            f = z.file(key, "toml")
            f.parent.mkdir(parents=True)
            f.write_text('[field]\nid = 1\n' + "".join(f'[[flag]]\nname = "f{n}"\nindex = {12199 + n}\n' for n in (1, 2, 3)) + "".join(
                f'[[gateway]]\nname = "{ex}"\nlater = [{", ".join(f"{{ requires_flag = {chr(34)}{f_}{chr(34)}, to = {z.rooms[k]["id"]} }}" for f_, k in mine)}]\n'
                for ex, mine in rows[key].items() if mine), encoding="utf-8")
        got = set()
        for f in checks.check_turns(z, checks.room_files(z), z.walked):
            text = f.text.split(". Each takes")[0]
            got |= {tuple(d) for d in re.findall(r"(\w+)\.(to_\w+)", text)} | ({(f.where, m[1]) for m in [re.match(r"the door (\w+) leads to", text)] if m})
        wrong = _played(z, rows, story)
        assert got == wrong, (seed, sorted(got ^ wrong), rows)
        named, played = named + len(got), played + sum(len(r["exits"]) for r in z.rooms.values())
    assert named > 200 and played > 1500, (named, played)

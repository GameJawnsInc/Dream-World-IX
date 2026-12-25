"""A story's place in a player's save is a number in its ``[[journey]]`` row: ``save = N`` (journey.Journey.number).

It used to be the place of the row. A save finds the room the player left by it, so a row that was moved, cut out or put
between two others led *Continue* into the wrong story, and so did two people who each added one. A file that says no
numbers goes on that way, which tests/test_rearrange_stories.py holds.

All pure: hand-made campaigns, and the hubs are built and played as in test_home_hub.py, on any checkout."""
from __future__ import annotations

import shutil
import tomllib

import pytest

from ff9mapkit import build, campaign, home, journey, journeyconvert, rearrange, stamp
from ff9mapkit.cli import main
from ff9mapkit.journey import JourneyError

from ._playthrough import stand_in
from .test_home_hub import AERIE, KEEPER, MENU, STAY, _own_hub, _play
from .test_journey_doors import BODY
from .test_journeyconvert import PLAIN
from .test_journeystart import _campaign, _write
from .test_startcard import FREYA, HUB_ID, STEINER, ZIDANE, _aerie, _lint, _village

ROW = '[[journey]]\ncampaigns = ["{}"]\nsave = {}\n\n'
OLD = '[[journey]]\ncampaigns = ["{}"]\n\n'
DALI = '[[journey]]\nid = "dali"\nname = "Dali"\nentry = 30840\n\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _say_flags(cdir, first, k=64):
    """Let the rows of a campaign say their rooms' story flags, from ``first`` on."""
    plan = campaign.load_campaign(cdir / "campaign.toml")
    plan.flags_per_field = k
    for i, m in enumerate(plan.rows):
        m.flags = (first + i * k,)
    (cdir / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8", newline="\n")
    return cdir


def _numbers(path) -> dict:
    """``{story: (its number, the first and last flags of its campaigns)}``."""
    h = journey.home_of(journey.load_journeys(path))
    return {j.id: (s.number, [h.spans[f] for f in j.campaigns]) for j, s in zip(h.rows, h.stories)}


def _rows(path) -> list:
    return tomllib.loads(path.read_text(encoding="utf-8"))["journey"]


def _again(g, path):
    """The save of ``g`` in the hub as its files are now."""
    for old in path.parent.glob("dist*"):
        shutil.rmtree(old)
    new = _play(path)
    new.save, new.places = g.save, g.places
    return new.enter(HUB_ID, 0)


# ---------------------------------------------------------------- what a save knows
def test_one_save_goes_on_whatever_becomes_of_the_rows(tmp_path):
    """The author moves the rows, puts a story in between, and cuts one out. Everybody else is where the player left them."""
    _say_flags(_aerie(tmp_path), 9000)
    _say_flags(_village(tmp_path), 10000)
    p = _own_hub(tmp_path, ROW.format("aerie", 1) + ROW.format("village", 2))
    g = _play(p).talk(AERIE, "Begin").enter(6002, 7).enter(HUB_ID, 0).talk("village").enter(6101, 3).enter(HUB_ID, 0)
    was = _numbers(p)

    _say_flags(_campaign(tmp_path, "cave", 6300, ["CAVE"], extra={"CAVE": BODY}), 11000)
    _own_hub(tmp_path, ROW.format("village", 2) + DALI + ROW.format("cave", 3) + ROW.format("aerie", 1))
    assert {i: n for i, n in _numbers(p).items() if i != "cave"} == was and _lint(p)[0] == []
    g = _again(g, p).talk("village", "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party) == (6101, 3, [ZIDANE])
    assert g.shown[0][1] == ["village", "Dali", "cave", AERIE, STAY]
    g.enter(HUB_ID, 0).talk("cave")
    assert g.at == 6300                                                  # nobody has been there: it begins at once

    _own_hub(tmp_path, ROW.format("cave", 3) + ROW.format("aerie", 1))
    g = _again(g.enter(HUB_ID, 0), p).talk(AERIE, "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party, g["Global.UInt16[0]"]) == (6002, 7, [FREYA, STEINER], 300)

    _own_hub(tmp_path, ROW.format("cave", 3) + ROW.format("aerie", 1) + ROW.format("village", 2))
    assert _again(g.enter(HUB_ID, 0), p).talk("village", "Continue").at == 6101


def test_the_number_is_where_the_record_lies(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, DALI + ROW.format("village", 5) + ROW.format("aerie", 2))
    m = journey.load_journeys(p)
    assert [(j.id, j.number, j.place, j.save) for j in m.rows] == [
        ("dali", 1, 0, None), ("village", 5, 1, 5), ("aerie", 2, 2, 2)]
    h = journey.home_of(m)
    assert [s.record.base for s in h.stories] == [home.Record(5).base, home.Record(2).base] and h.floor == home.floor(5)
    room = tmp_path / "aerie" / "YARD" / "YARD.field.toml"
    proj = build.FieldProject.load(room, home=journey.place_of(room, 6001))
    (row,) = stamp.compute([proj], mod_name="m")["members"]
    assert row["story"] == 2


def test_a_file_that_says_no_numbers_counts_its_rows(tmp_path):
    """Its saves go by them, and by those of the rows into a single room too."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, DALI + OLD.format("aerie") + OLD.format("village"))
    m = journey.load_journeys(p)
    assert [j.number for j in m.rows] == [1, 2, 3] and not m.numbered and m.wrong_saves == []


# ---------------------------------------------------------------- what is wrong with them
@pytest.mark.parametrize("second, says", [
    (ROW.format("village", 1), "journeys 'aerie' and 'village' both say save = 1"),
    (OLD.format("village"), "journey 'village': its row says no number for a save, and other rows do"),
    (ROW.format("village", 1).rstrip() + "\nremoved = true\n", "journeys 'aerie' and 'village' both say save = 1"),
    (OLD.format("village").rstrip() + "\nremoved = true\n", "journey 'village': its row says no number for a save"),
])
def test_two_stories_never_have_one_number(tmp_path, capsys, second, says):
    """A story that was taken out has its own too: a save that knows it is still out there. The deploy builds nothing."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _own_hub(tmp_path, ROW.format("aerie", 1) + second)
    errors, _ = _lint(p)
    assert len(errors) == 1 and says in errors[0] and errors[0].endswith(" is free.")
    assert main(["lint-journey", str(p)]) == 2 and says in capsys.readouterr().err
    with pytest.raises(JourneyError, match="journeys.toml: journey"):                       # nor does a build of one room
        journey.place_of(tmp_path / "aerie" / "LIFT" / "LIFT.field.toml", 6000)
    hub = tmp_path / "HOME" / "HOME.field.toml"
    problems = build.validate(build.FieldProject.load(hub, home=journey.place_of(hub, HUB_ID)))
    assert any(says in x for x in problems)


def test_a_free_number_is_named(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, ROW.format("aerie", 1) + OLD.format("village"))
    m = journey.load_journeys(p)
    assert "3 is free" in m.wrong_saves[0] and m.free_saves == list(range(3, home.MAX_STORIES + 1))
    p = _write(tmp_path, ROW.format("village", 1) + ROW.format("aerie", 3))
    assert journey.load_journeys(p).free_saves[:2] == [2, 4]


@pytest.mark.parametrize("n, says", [("0", "save = 0, but a hub can keep"), ("53", "the numbers 1 to 52 only"),
                                     ("true", "save must be a whole number"), ('"two"', "save must be a whole number")])
def test_a_number_that_no_record_can_have(tmp_path, n, says):
    _aerie(tmp_path)
    p = _write(tmp_path, ROW.format("aerie", n))
    with pytest.raises(JourneyError, match=says):
        journey.load_journeys(p)


def test_a_row_into_a_single_room_has_no_use_for_one(tmp_path):
    p = _write(tmp_path, DALI.rstrip() + "\nsave = 4\n")
    m = journey.load_journeys(p)
    assert "journey 'dali': nothing reads 'save'" in m.journeys[0].unread[0] and not m.numbered


# ---------------------------------------------------------------- who writes them
def test_a_new_hub_numbers_its_stories():
    new = journey.new_hub(journeys=[{"campaigns": ["a"]}, {"id": "dali", "entry": 4100}, {"campaigns": ["b", "c"]}])
    raw = tomllib.loads(new.journeys)
    assert raw["format"] == 2 and [r.get("save") for r in raw["journey"]] == [1, None, 2]
    assert new.journeys.count(journey.SAVE_SAYS) == 2
    empty = journey.new_hub().journeys                                   # nothing in it needs a newer kit yet
    assert "format" not in tomllib.loads(empty) and "# save = 1 " in empty
    assert "format" not in tomllib.loads(journey.new_hub(journeys=[{"id": "dali", "entry": 4100}]).journeys)


def test_a_new_story_gets_the_lowest_number_that_nobody_ever_had(tmp_path):
    for folder in ("a", "b", "c", "d"):
        _campaign(tmp_path, folder, 6000, ["ROOM"])
    p = tmp_path / "journeys.toml"
    p.write_text(journey.new_hub(hub_id=HUB_ID).journeys, encoding="utf-8")

    def add(folder):
        p.write_text(journey.with_row(p.read_text(encoding="utf-8"), journey.story_row(journey.load_journeys(p), [folder])),
                     encoding="utf-8")
        return _rows(p)[-1]["save"]
    assert [add("a"), add("b")] == [1, 2] and tomllib.loads(p.read_text(encoding="utf-8"))["format"] == 2
    rearrange.take_out_story(p, "b").apply()
    assert add("c") == 3
    p.write_text(p.read_text(encoding="utf-8").replace("save = 1 ", "save = 7 "), encoding="utf-8")
    assert add("d") == 1


def test_a_hub_that_counts_its_rows_goes_on_that_way(tmp_path):
    """One number among rows without would move all of them."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, OLD.format("aerie"))
    was = p.read_text(encoding="utf-8")
    row = journey.story_row(journey.load_journeys(p), ["village"])
    assert "save" not in row and journey.with_row(was, row) == was.rstrip("\n") + "\n\n" + row
    p.write_text(journey.with_row(was, row), encoding="utf-8")
    assert _lint(p)[0] == [] and [j.number for j in journey.load_journeys(p).rows] == [1, 2]


def test_a_file_that_gets_its_first_number_says_the_new_format(tmp_path):
    """Whatever stands at its top; a kit that does not know `save` would lead a save into the wrong story."""
    row = '[[journey]]\ncampaigns = ["a"]\nsave = 1\n'
    for top, then in (("[hub]\nid = 4500\n", "format = 2\n\n[hub]\nid = 4500\n"),
                      ("# Mine.\n\n# the hub\n[hub]\n", "# Mine.\n\nformat = 2\n\n# the hub\n[hub]\n"),
                      ("# Mine.\nformat = 1   # old\n\n[hub]\n", "# Mine.\nformat = 2   # old\n\n[hub]\n")):
        assert journey.with_row(top, row) == then + "\n" + row
    assert journey.with_row("[hub]\n", DALI) == "[hub]\n\n" + DALI


def test_converted_rows_are_numbered_like_the_others(tmp_path):
    for folder, base in (("aerie", 6000), ("village", 6100), ("cave", 6300)):
        _campaign(tmp_path, folder, base, [folder.upper()], extra={folder.upper(): BODY})
    rows = PLAIN.format("village", "VILLAGE") + "\n" + PLAIN.format("cave", "CAVE")

    def saves(first):
        p = _write(tmp_path, first + rows)
        journeyconvert.apply(journeyconvert.plan(p, keep_hub=True))      # (the campaigns keep the card of the first time)
        assert _lint(p)[0] == []
        return [r.get("save") for r in _rows(p)]
    assert saves("") == [1, 2]
    assert saves(ROW.format("aerie", 2)) == [2, 1, 3]
    assert saves(OLD.format("aerie")) == [None, None, None]


# ---------------------------------------------------------------- taking out, moving, renaming
def test_a_change_goes_to_the_row_and_not_to_the_number(tmp_path):
    _say_flags(_aerie(tmp_path), 9000)
    _say_flags(_village(tmp_path), 10000)
    p = _own_hub(tmp_path, DALI + ROW.format("village", 1) + ROW.format("aerie", 2))
    was, before = p.read_bytes(), _numbers(p)

    out = rearrange.take_out_story(p, "aerie")
    assert "so that no other story gets its place in a save" in out.says[0]
    out.apply()
    assert ["removed" in r for r in _rows(p)] == [False, False, True] and journey.removed_says(journey.load_journeys(p)) in \
        p.read_text(encoding="utf-8")
    assert _numbers(p) == {"village": before["village"]}
    rearrange.put_back_story(p, "aerie").apply()
    assert p.read_bytes() == was

    rearrange.rename_story(p, "dali", "Dalí").apply()
    assert [r.get("name") for r in _rows(p)] == ["Dalí", None, None]
    rearrange.order_stories(p, ["aerie", "village", "dali"]).apply()
    text = p.read_text(encoding="utf-8")
    assert 'order = ["aerie", "village", "dali"]' in text and "keep their places" not in text
    assert _numbers(p) == before and [j.id for j in journey.load_journeys(p).journeys] == ["aerie", "village", "dali"]


def test_the_rows_keep_their_places_while_a_campaign_counts_from_them(tmp_path):
    """The stories say their numbers, and the rooms of an older campaign say none: their flags follow from the rows."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _own_hub(tmp_path, ROW.format("village", 1) + ROW.format("aerie", 2))
    before = _numbers(p)
    rearrange.order_stories(p, ["aerie", "village"]).apply()
    assert "# How the hub lists them. The rows below keep their places: the story flags" in p.read_text(encoding="utf-8")
    assert _numbers(p) == before


def test_an_unread_campaign_is_not_taken_out(tmp_path):
    _say_flags(_aerie(tmp_path), 9000)
    p = _own_hub(tmp_path, ROW.format("aerie", 1), KEEPER.format("keeper", 0) + MENU)
    shutil.rmtree(tmp_path / "aerie")
    said = rearrange.take_out_story(p, "aerie").says
    assert any("and another room could get them" in s for s in said)

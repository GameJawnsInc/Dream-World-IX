"""The app's "How the story starts" as a table of boxes (ff9mapkit.editor.storystart), and the helpers around it: what a
journeys.toml makes of a campaign's card, which campaigns it can list, and the row it writes for one.

The dialog around the boxes is in test_workspace_storystart.py; what the card means is in test_startcard.py. All pure."""
from __future__ import annotations

import tomllib

import pytest

from ff9mapkit import campaign, journey, tomltext
from ff9mapkit.editor.boxes import BadInput, whole_number
from ff9mapkit.editor.storystart import StoryStart

from .test_journey_doors import BODY
from .test_journeystart import _campaign, _write
from .test_startcard import ROWS, _aerie, _lint, _village, _with_card

OLD = '[[journey]]\nid = "s"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "LIFT" }\n'


def _changed(start, **now):
    """The file after these answers, parsed. Every other box still says what it said."""
    return tomllib.loads(start.changed(**{**start.boxes(), **now}))


# ---------------------------------------------------------------- the boxes
def test_the_boxes_say_what_the_file_says(tmp_path):
    start = StoryStart(_aerie(tmp_path) / "campaign.toml")
    assert start.boxes() == {"name": "Highgale Heights", "blurb": "Two knights and a very old lift.", "room": "LIFT",
                             "entrance": "0", "party": "freya, steiner", "beat": "300", "resume": True, "start_over": True}
    assert (start.rooms, start.also(), start.unread) == (["LIFT", "YARD", "HALL"], "1 flag, 1 word", "")


def test_a_campaign_without_a_card_has_empty_boxes(tmp_path):
    start = StoryStart(_village(tmp_path) / "campaign.toml")
    assert start.boxes() == {"name": "", "blurb": "", "room": "GATE", "entrance": "0", "party": "", "beat": "",
                             "resume": True, "start_over": True}
    assert start.also() == ""


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
@pytest.mark.parametrize("make", [_aerie, _village])
def test_boxes_nobody_changed_give_the_file_back(tmp_path, make, eol):
    p = make(tmp_path) / "campaign.toml"
    p.write_bytes(p.read_text(encoding="utf-8").replace("\n", eol).encode("utf-8"))
    start = StoryStart(p)
    assert start.changed(**start.boxes()) == tomltext.read(p) and (eol in tomltext.read(p))


def test_what_nobody_changed_stays_as_it_was_written(tmp_path):
    """One answer, one line: not a number written another way, not the line end of a text, no key that says what is so
    anyway."""
    p = _village(tmp_path, '\n[journey]\nname = "Aerie "\nblurb = """\nTwo knights.\nA lift.\n"""\nscenario = 0x12C\nparty = "freya"\n')
    text = tomltext.read(p := p / "campaign.toml").replace("entry_entrance  = 0\n", "")
    assert "entry_entrance" not in text
    p.write_bytes(text.encode("utf-8"))
    start = StoryStart(p)
    assert (start.boxes()["party"], start.boxes()["beat"], start.boxes()["entrance"]) == ("freya", "300", "0")
    assert start.changed(**{**start.boxes(), "party": "vivi"}) == text.replace('party = "freya"', 'party = ["vivi"]')


def test_an_answer_changes_its_own_key_and_no_other(tmp_path):
    p = _aerie(tmp_path) / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("scenario = 300", "scenario = 300   # after the storm"), encoding="utf-8")
    start, was = StoryStart(p), tomllib.loads(p.read_text(encoding="utf-8"))
    text = start.changed(**{**start.boxes(), "party": " vivi ,quina,", "room": "HALL", "entrance": "3"})
    now = tomllib.loads(text)
    assert now["journey"] == {**was["journey"], "party": ["vivi", "quina"]} and "# after the storm" in text
    assert (now["campaign"].pop("entry_field"), now["campaign"].pop("entry_entrance")) == ("HALL", 3)
    assert {k: v for k, v in was["campaign"].items() if not k.startswith("entry_")} == now["campaign"]


def test_an_emptied_box_takes_its_key_out(tmp_path):
    start = StoryStart(_aerie(tmp_path) / "campaign.toml")
    now = _changed(start, name=" ", blurb="", party="", beat="")["journey"]
    assert set(now) == {"flags", "words"}


def test_lines_of_the_text_before_the_story_stay_lines(tmp_path):
    start = StoryStart(_village(tmp_path) / "campaign.toml")
    assert _changed(start, blurb="It rains.\nIt always rains.\n")["journey"]["blurb"] == "It rains.\nIt always rains."


def test_the_beat_may_be_a_place(tmp_path):
    start = StoryStart(_aerie(tmp_path) / "campaign.toml")
    assert _changed(start, beat="Dali")["journey"]["scenario"] == "Dali"
    assert _changed(start, beat="2600")["journey"]["scenario"] == 2600


@pytest.mark.parametrize("now, box, says", [
    ({"party": "freya, Vaan"}, "party", "unknown party member 'Vaan'"),
    ({"party": "vivi, 1"}, "party", "it names somebody twice."),
    ({"party": "zidane, vivi, garnet, steiner, freya"}, "party", "four people walk together at most"),
    ({"beat": "Dalli"}, "beat", "'Dalli' is no number, and no place in the game's story. Browse… lists them all."),
    ({"beat": "99999"}, "beat", "99999 out of range (0-32767)"),
    ({"beat": "2.5"}, "beat", "'2.5' is no number"),
    ({"entrance": "x"}, "entrance", "must be a whole number"),
    ({"entrance": "-1"}, "entrance", "must be from 0 to 32767"),
])
def test_a_value_that_can_not_be_used_names_its_box(tmp_path, now, box, says):
    start = StoryStart(_aerie(tmp_path) / "campaign.toml")
    with pytest.raises(BadInput) as e:
        _changed(start, **now)
    label = {"party": "Party", "beat": "Story beat", "entrance": "Entrance"}[box]
    assert e.value.box == box and says in str(e.value) and str(e.value).startswith(label)


def test_a_wrong_value_that_was_there_already_is_not_in_the_way(tmp_path):
    """The check of the file names it. The dialog changes the name all the same."""
    start = StoryStart(_aerie(tmp_path, '\n[journey]\nparty = ["Vaan"]\n') / "campaign.toml")
    assert _changed(start, name="Aerie")["journey"] == {"party": ["Vaan"], "name": "Aerie"}


def test_a_file_that_can_not_be_edited_safely_is_refused_as_a_whole(tmp_path):
    p = _aerie(tmp_path) / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace('name = "Highgale Heights"', '"na\\u006de" = "Highgale Heights"'), encoding="utf-8")
    start = StoryStart(p)
    with pytest.raises(BadInput, match="campaign.toml: ") as e:
        _changed(start, name="Aerie")
    assert e.value.box is None


def test_a_character_of_the_storys_own_can_walk_along(tmp_path):
    """The character is defined in a room of the campaign that the story goes on in."""
    _village(tmp_path)
    room = tmp_path / "village" / "GATE" / "GATE.field.toml"
    room.write_text(room.read_text(encoding="utf-8") + '\n[[playable]]\nid = 13\nname = "Ondine"\nborrow = "vivi"\n', encoding="utf-8")
    p = _aerie(tmp_path) / "campaign.toml"
    m = journey.load_journeys(_write(tmp_path, '[[journey]]\ncampaigns = ["aerie", "village"]\n'))
    assert _changed(StoryStart(p, journey.joined(m, "aerie")), party="freya, Ondine")["journey"]["party"] == ["freya", "Ondine"]
    with pytest.raises(BadInput, match="'Ondine'"):
        _changed(StoryStart(p), party="freya, Ondine")


@pytest.mark.parametrize("room, says", [
    ("", ""),
    ("\n[startup]\nflags = [{ flag = 11000 }]\n", ""),             # not what the boxes are about
    ('\n[party]\nadd = ["vivi"]\n', "LIFT itself adds Vivi, every time somebody walks in."),
    ('\n[party]\nremove = ["zidane"]\nadd = ["freya", 3]\n',
     "LIFT itself adds Freya and Steiner, and takes out Zidane, every time somebody walks in."),
    ('\n[startup]\nscenario = "Ice Cavern"\nonce = 8900\n',
     "LIFT itself sets the story beat to 2500, the first time somebody walks in."),
    ('\n[party]\nadd = ["Ondine", "vivi", "dagger"]\n\n[[playable]]\nid = 13\nname = "Ondine"\nborrow = "vivi"\n',
     "LIFT itself adds Ondine, Vivi and Garnet, every time somebody walks in."),
    ('\n[party]\nadd = ["Vaan"]\n', ""),                          # the room's own check says what is wrong with it
])
def test_what_the_first_room_changes_by_itself(tmp_path, room, says):
    """Its own tables run after the card, so an empty Party box is not the whole of it."""
    start = StoryStart(_aerie(tmp_path, card="", extra={"LIFT": room}) / "campaign.toml")
    assert start.room_sets("LIFT") == says and start.room_sets("YARD") == start.room_sets("") == ""


@pytest.mark.parametrize("where", ["its own rooms", "the campaign it goes on in"])
def test_a_slice_of_the_game_starts_anew_unless_the_card_says_else(tmp_path, where):
    p, other = _aerie(tmp_path, "\n[journey]\n") / "campaign.toml", _village(tmp_path) / "campaign.toml"
    into = p if where == "its own rooms" else other
    into.write_text(into.read_text(encoding="utf-8").replace("[campaign]\n", "[campaign]\nverbatim = true\n", 1), encoding="utf-8")
    m = journey.load_journeys(_write(tmp_path, '[[journey]]\ncampaigns = ["aerie", "village"]\n'))
    start = StoryStart(p, journey.joined(m, "aerie"))
    assert start.boxes()["resume"] is False
    p.write_text(start.changed(**{**start.boxes(), "resume": True}), encoding="utf-8")
    again = StoryStart(p, journey.joined(m, "aerie"))
    assert again.card == {"resume": True} and again.boxes()["resume"] is True
    assert "journey" not in _changed(again, resume=False) or "resume" not in _changed(again, resume=False)["journey"]


def test_no_place_is_kept_and_no_start_over(tmp_path):
    start = StoryStart(_aerie(tmp_path, "\n[journey]\n") / "campaign.toml")
    assert _changed(start, resume=False, start_over=False)["journey"] == {"resume": False, "start_over": False}


# ---------------------------------------------------------------- why nothing reads the card
@pytest.mark.parametrize("rows, why", [
    (OLD, "journey 's' has an `entry`, and starts as its own row says"),
    ('[[journey]]\ncampaigns = ["village", "aerie"]\n', "it is not the first campaign of journey 'village'"),
    ('[[journey]]\nid = "s"\nentry = 6001\n', "journey 's' starts in its room 6001, and as its own row says"),
    ('[[journey]]\ncampaigns = ["aerie"]\n', ""),
    ('[[journey]]\ncampaigns = ["village"]\n', ""),                       # nobody leads here: New Game does
    (OLD + '\n[[journey]]\ncampaigns = ["aerie"]\n', ""),
])
def test_the_dialog_says_when_the_hub_starts_the_story_another_way(tmp_path, rows, why):
    p = _aerie(tmp_path) / "campaign.toml"
    _village(tmp_path)
    _write(tmp_path, rows)
    ids = {m.new_id for m in campaign.load_campaign(p).members}
    unread = StoryStart(p, journey.joined_beside(p.parent, ids)).unread
    assert unread.startswith(why) if why else unread == ""


@pytest.mark.parametrize("rows, why", [(OLD, "has an `entry`"), (ROWS, ""), ('[[journey]]\nid = "s"\nentry = 6001\n', "room 6001")])
def test_a_campaign_that_is_checked_alone_says_it_too(tmp_path, rows, why):
    p = _aerie(tmp_path) / "campaign.toml"
    _village(tmp_path)
    _write(tmp_path, rows)
    said = [w for w in campaign.lint_campaign(campaign.load_campaign(p), p.parent)[1] if "[journey] table has no effect" in w]
    assert len(said) == bool(why) and all(why in w for w in said)
    p.write_text(p.read_text(encoding="utf-8").replace("\n[journey]", "\n[journeys]", 1), encoding="utf-8")   # no card, no word
    assert not [w for w in campaign.lint_campaign(campaign.load_campaign(p), p.parent)[1] if "has no effect here" in w]


def test_what_a_journeys_file_adds_to_a_campaign(tmp_path):
    """Where the story that starts here goes on: nowhere, for a campaign that it only comes through."""
    _aerie(tmp_path)
    _village(tmp_path)
    m = journey.load_journeys(_write(tmp_path, '[[journey]]\ncampaigns = ["aerie", "village"]\n'))
    assert [(plan.name, cdir) for plan, cdir in journey.joined(m, "aerie").leads_on] == [("village", tmp_path / "village")]
    assert journey.joined(m, "village").leads_on == [] and journey.card_unread(m, "cave", {6300}) == ""


def test_the_rows_that_lead_into_a_campaign(tmp_path):
    cdir, other = _aerie(tmp_path), _village(tmp_path)
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n\n[[journey]]\nid = "yard"\nname = "The Yard"\nentry = 6001\n')
    path, rows = journey.rows_beside(cdir, {6000, 6001, 6002})
    assert path == p and [(j.id, j.name) for j in rows] == [("aerie", "Highgale Heights"), ("yard", "The Yard")]
    assert journey.rows_beside(other, {6100, 6101}) is None


# ---------------------------------------------------------------- the row of a new story
def test_the_campaigns_that_a_file_can_list(tmp_path):
    _aerie(tmp_path)
    _campaign(tmp_path / "far", "town", 6200, ["GATE"], extra={"GATE": BODY})
    _campaign(tmp_path / "far" / "farther", "cave", 6300, ["GATE"], extra={"GATE": BODY})
    _campaign(tmp_path / ".old", "aerie", 6400, ["GATE"], extra={"GATE": BODY})
    assert journey.campaigns_below(tmp_path) == ["aerie", "far/town"]
    assert journey.campaigns_below(tmp_path / "nowhere") == []


def test_a_row_for_a_story_of_ones_own(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    _campaign(tmp_path / "far", "village", 6200, ["PIER"], extra={"PIER": BODY})
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["village"]\n')
    m = journey.load_journeys(p)
    row = journey.story_row(m, [" far/../aerie/ ", "far\\village"])        # as the disk spells them
    assert tomllib.loads(row)["journey"] == [{"campaigns": ["aerie", "far/village"]}]
    row = journey.story_row(m, ["far/village"])                             # `village` is the name of another story
    assert tomllib.loads(row)["journey"] == [{"id": "village_2", "campaigns": ["far/village"]}]
    p.write_text(p.read_text(encoding="utf-8") + "\n" + row, encoding="utf-8")
    assert [j.id for j in journey.load_journeys(p).journeys] == ["village", "village_2"] and _lint(p)[0] == []


@pytest.mark.parametrize("folders, says", [
    (["nowhere"], "There is no campaign in "), ([""], "There is no campaign in "), (["aerie", "aerie"], "'aerie' is named twice."),
    (["aerie", "village"], "'village' is in the story 'village' already."), (["a/b/c"], "'a/b/c' is too far from "),
    (["cave"], "'cave' is in the story 'village' already."),
    ([], "a story needs the folder of at least one campaign"),
])
def test_campaigns_that_can_not_be_a_story(tmp_path, folders, says):
    _aerie(tmp_path)
    _village(tmp_path)
    _campaign(tmp_path / "a" / "b", "c", 6200, ["PIER"], extra={"PIER": BODY})
    _campaign(tmp_path, "cave", 6300, ["PIER"], extra={"PIER": BODY})
    (tmp_path / "campaign.toml").write_text((tmp_path / "cave" / "campaign.toml").read_text(encoding="utf-8"), encoding="utf-8")
    m = journey.load_journeys(_write(tmp_path, '[[journey]]\ncampaigns = ["village", "cave"]\n'))
    with pytest.raises(journey.JourneyError) as e:
        journey.story_row(m, folders)
    assert str(e.value).startswith(says)


def test_a_new_hub_lists_stories_and_installed_fields(tmp_path):
    _with_card(_campaign(tmp_path / "far", "aerie", 6200, ["PIER"], extra={"PIER": BODY}), "\n[journey]\n")
    _aerie(tmp_path)
    m = journey.load_journeys(journey.new_hub(hub_id=4500, journeys=[
        {"campaigns": ["aerie"]}, {"campaigns": ["far/aerie"]}, {"id": "dali", "name": "Dali", "entry": 4100}]).write(tmp_path))
    assert [(j.id, j.card is not None, j.entry.field) for j in m.journeys] == [
        ("aerie", True, "LIFT"), ("aerie_2", True, "PIER"), ("dali", False, 4100)]


# ---------------------------------------------------------------- the boxes in general
def test_a_box_that_holds_a_number():
    assert whole_number(" 12 ", box="a", what="A") == 12 and whole_number("", box="a", what="A", default=7) == 7
    for value, kw, says in (("", {}, "A is empty. Type a whole number."), ("x", {}, "A must be a whole number, and 'x' is not one."),
                            ("5", {"lo": 6}, "A must be 6 or more; 5 is not."), ("5", {"hi": 4}, "A must be 4 or less; 5 is not."),
                            ("5", {"lo": 6, "hi": 9, "range_why": " Why."}, "A must be from 6 to 9; 5 is not. Why.")):
        with pytest.raises(BadInput) as e:
            whole_number(value, box="a", what="A", **kw)
        assert (e.value.box, str(e.value)) == ("a", says)

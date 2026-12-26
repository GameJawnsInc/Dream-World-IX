"""`ff9mapkit convert-journey`: a journeys.toml whose rows say how each story starts, turned into a home (journeyconvert.py).

It rewrites the author's own files, so most of this is about what must not happen: a story that starts in another way than
before, a comment that is lost, a file left half done. All pure: hand-made campaigns, and the built hub is played."""
from __future__ import annotations

import difflib
import subprocess
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, fsutil, home, journey, journeyconvert, provision, tomltext
from ff9mapkit.cli import main
from ff9mapkit.journey import JourneyError

from ._playthrough import stand_in
from .test_home_hub import _camera, _play
from .test_journey_doors import BODY, DOOR
from .test_journeystart import HUB, _campaign, _write
from .test_startcard import FREYA, HUB_ID, STEINER, VIVI, ZIDANE

REPO = Path(__file__).resolve().parents[2]
#: an old row that says everything a row can say about a start, with a note behind and above it
ROW = '''[[journey]]
id = "sky"                             # its place in the save goes by this
name = "The Sky Road"                  # as the menu has it
campaigns = ["aerie"]
# they take the lift
entry = { campaign = "aerie", field = "YARD" }
entrance = 3                           # by the gate,
                                       # not by the well
set_scenario = 250
set_flags = [{ flag = "lift_down", value = 1 }]
set_words = [{ byte = 1200, value = 5 }]
party_add = ["vivi"]
party_remove = ["zidane"]
exits = [300]                          # the way back into the real game
[journey.seed]                         # what else it starts with
scenario = 300                         # the lift has come down
party = ["Freya"]
flags = [{ flag = 11001, value = 1 }]
inventory = [["Potion", 5]]            # a New Game's bag
'''
PLAIN = '[[journey]]\nid = "{0}"\nname = "{0}"\ncampaigns = ["{0}"]\nentry = {{ campaign = "{0}", field = "{1}" }}\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _aerie(root, **extra):
    return _campaign(root, "aerie", 6000, ["LIFT", "YARD", "HALL"], flags=[{"name": "lift_down", "index": 11000}],
                     extra={r: BODY + extra.get(r, "") for r in ("LIFT", "YARD", "HALL")})


def _village(root, **extra):
    return _campaign(root, "village", 6100, ["GATE", "WELL"], extra={r: BODY + extra.get(r, "") for r in ("GATE", "WELL")})


def _toml(p) -> dict:
    return tomllib.loads(Path(p).read_text(encoding="utf-8"))


def _files(root) -> dict:
    """Every file below ``root`` with its bytes."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _convert(p, **kw) -> "journeyconvert.Conversion":
    conv = journeyconvert.plan(p, **kw)
    journeyconvert.apply(conv)
    return conv


def _start(g) -> tuple:
    """What a pick did: the room, the entrance, the party, the story point, two flags and a word."""
    return g.at, g["Global.Int16[2]"], sorted(g.party), g["Global.UInt16[0]"], g.flags(11000, 11001), g["Global.UInt16[1200]"]


# ---------------------------------------------------------------- the row
def test_what_a_row_says_about_the_start_moves_onto_the_card(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    conv = _convert(p)
    assert [name for name, _says in conv.stories] == ["The Sky Road"] and not conv.left
    row = _toml(p)["journey"][0]
    assert row == {"id": "sky", "campaigns": ["aerie"], "save": 1, "exits": [300], "seed": {"inventory": [["Potion", 5]]}}
    plan = campaign.load_campaign(tmp_path / "aerie" / "campaign.toml")
    assert (plan.entry_name, plan.entry_entrance) == ("YARD", 3)
    assert plan.journey == {"name": "The Sky Road", "party": ["vivi", "freya"], "scenario": 300,
                            "flags": [{"flag": "lift_down", "value": 1}, {"flag": 11001, "value": 1}],
                            "words": [{"byte": 1200, "value": 5}]}
    (j,) = journey.load_journeys(p).journeys
    assert j.card is not None and j.wrong == j.unread == []
    assert journeyconvert.plan(p).edits == []                            # and it is done with that


def test_nothing_the_author_wrote_beside_it_is_lost(tmp_path):
    """A note goes where the thing it is about goes. What stays in the row keeps its own."""
    _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    _convert(p)
    left = p.read_text(encoding="utf-8")
    assert 'id = "sky"                             # its place in the save goes by this\n' in left
    assert "exits = [300]                          # the way back into the real game\n" in left
    assert '[journey.seed]                         # what else it starts with\n' in left
    assert 'inventory = [["Potion", 5]]            # a New Game\'s bag\n' in left
    card = (tmp_path / "aerie" / "campaign.toml").read_text(encoding="utf-8").partition("[journey]\n")[2]
    assert card.startswith('# they take the lift\n# by the gate,\n# not by the well\n# as the menu has it\nname = "The Sky Road"\n')
    assert "# the lift has come down\nscenario = 300\n" in card
    assert f"save = 1   {journey.SAVE_SAYS}\n" in left
    assert left.count("#") == 6                                          # these five, and the one at [hub] room


def test_a_note_about_something_the_card_does_not_say_is_kept_too(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, '[[journey]]\nid = "a"\nname = "Road #9"   # the ninth\ncampaigns = ["aerie"]\n'
                         'entry = { campaign = "aerie", field = "LIFT" }\nparty_add = ["zidane"]   # nobody else\n'
                         '[journey.seed]   # how it was\nscenario = 40\n')
    _convert(p)
    assert (tmp_path / "aerie" / "campaign.toml").read_text(encoding="utf-8").partition("[journey]\n")[2].startswith(
        '# how it was\n# nobody else\n# the ninth\nname = "Road #9"\nscenario = 40\n\n')
    assert _toml(p)["journey"] == [{"id": "a", "campaigns": ["aerie"], "save": 1}]


def test_the_card_stands_by_itself_in_the_file(tmp_path):
    """Between blank lines, wherever the [campaign] table is; and at the end of a file that ends without a line end."""
    f = _aerie(tmp_path) / "campaign.toml"
    text = f.read_text(encoding="utf-8")
    table = text[text.index("[campaign]"):text.index("\n\n# Members")]
    rows = text[text.index("[[field]]"):].rstrip("\n")
    for text, after in ((table + "\n" + rows, "\n\n[[field]]"), (rows + "\n" + table, "")):
        f.write_text(text, encoding="utf-8")
        journeyconvert.apply(journeyconvert.plan(_write(tmp_path, PLAIN.format("aerie", "LIFT")), keep_hub=True))
        assert (table + "\n\n# The story that starts here, in entry_field: how it begins, and what a hub shows for it "
                "(docs/JOURNEYS.md).\n[journey]\nname = \"aerie\"" + after) in f.read_text(encoding="utf-8")


def test_the_story_starts_as_it_did(tmp_path):
    """The old hub and the new one, built and played: the same room, entrance, party, story point, flags and words."""
    played = []
    for folder in ("old", "new"):
        root = tmp_path / folder
        root.mkdir()
        _aerie(root, YARD='\n[party]\nadd = ["steiner"]\n')
        _village(root)
        _camera(root)
        p = _write(root, ROW + PLAIN.format("village", "GATE"))
        if folder == "new":
            _convert(p)
        g = _play(p)
        played.append((_start(g.talk("The Sky Road")), _start(_play(p).talk("village"))))
    assert played[0] == played[1]
    assert played[1][0] == (6001, 3, [VIVI, STEINER, FREYA], 300, [1, 1], 5) and played[1][1][:3] == (6100, 0, [ZIDANE])


def test_and_is_remembered_from_then_on(tmp_path):
    _aerie(tmp_path)
    _camera(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT"))
    assert _convert(p).stories == [("aerie", ["how it starts is on a card in aerie/campaign.toml: Zidane alone, at story 0",
                                              "the hub remembers where the player left it"])]
    g = _play(p).talk("aerie").enter(6002, 7).enter(HUB_ID, 0).talk("aerie", "Continue")
    assert (g.at, g["Global.Int16[2]"]) == (6002, 7)


def test_the_party_is_who_walks_in_the_first_room(tmp_path):
    """The room's own [party] ran after the pick. The card says the outcome, and that the table is needless now."""
    _aerie(tmp_path, LIFT='\n[party]\nremove = ["zidane"]\nadd = ["freya", "steiner"]\n')
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT") + '[journey.seed]\nparty = ["Freya"]\n')
    conv = _convert(p)
    assert campaign.load_campaign(tmp_path / "aerie" / "campaign.toml").journey["party"] == ["freya", "steiner"]
    assert "LIFT sets the party itself each time somebody walks in" in journeyconvert.report(conv)


def test_a_room_whose_party_the_card_does_not_say_is_not_called_needless(tmp_path):
    cdir = _aerie(tmp_path, LIFT='\n[party]\nadd = ["steiner"]\n')
    p = cdir / "campaign.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("\n[[field]]", '\n[journey]\nparty = ["freya"]\n\n[[field]]', 1),
                 encoding="utf-8")
    conv = journeyconvert.plan(_write(tmp_path, PLAIN.format("aerie", "LIFT")))
    assert conv.stories and "sets the party itself" not in journeyconvert.report(conv)


def test_five_people_are_four_as_in_the_game(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT") + 'party_add = ["vivi", "garnet", "steiner", "freya"]\n')
    _convert(p)
    assert campaign.load_campaign(tmp_path / "aerie" / "campaign.toml").journey["party"] == ["zidane", "vivi", "garnet", "steiner"]


def test_a_character_you_made_goes_onto_the_card_by_name(tmp_path):
    _aerie(tmp_path, LIFT='\n[[playable]]\nid = 12\nname = "Kuja"\nborrow = "zidane"\n')
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT") + 'party_add = ["Kuja"]\n')
    _convert(p)
    assert campaign.load_campaign(tmp_path / "aerie" / "campaign.toml").journey["party"] == ["zidane", "kuja"]
    assert journey.lint_manifest(journey.load_journeys(p))[0] == []


def test_a_slice_of_the_real_game_still_starts_anew(tmp_path):
    """Whole copies of real rooms live on the game's own flags, so their stories are not remembered. The report says that
    the pick clears those flags now, which the old row did not do."""
    _aerie(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT"))
    f = tmp_path / "aerie" / "campaign.toml"
    f.write_text(f.read_text(encoding="utf-8").replace("[campaign]\n", "[campaign]\nverbatim = true\n", 1), encoding="utf-8")
    said = journeyconvert.report(journeyconvert.plan(p))
    assert "it still starts anew at every pick, because it copies rooms of the real game whole" in said
    assert "clears the real game's own story flags" in said and "remembers" not in said


# ---------------------------------------------------------------- the row's own shapes
@pytest.mark.parametrize("start", [
    'seed = { scenario = 300, inventory = [["Potion", 5]] }   # all at once\n',
    'seed.scenario = 300\nseed.inventory = [["Potion", 5]]\n',
    '[journey.seed]\nscenario = 300\ninventory = [\n  ["Potion", 5],   # five of them\n]\n',
    '[journey."seed"]\n"scenario" = 300\ninventory = [["Potion", 5]]\n',
])
def test_every_way_to_write_the_seed(tmp_path, start):
    _aerie(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT") + start + '\n[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    _convert(p)
    rows = _toml(p)["journey"]
    assert rows[0] == {"id": "aerie", "campaigns": ["aerie"], "save": 1, "seed": {"inventory": [["Potion", 5]]}}
    assert rows[1] == {"id": "x", "name": "X", "entry": 30800}
    assert campaign.load_campaign(tmp_path / "aerie" / "campaign.toml").journey["scenario"] == 300


def test_a_start_in_tables_of_its_own(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, '[[journey]]\nid = "a"\nname = "A"\ncampaigns = ["aerie"]\n[journey.entry]\ncampaign = "aerie"\n'
                         'field = "HALL"\n[[journey.set_flags]]\nflag = 11001\nvalue = 1\n[[journey.set_flags]]\n'
                         'flag = 11002\nvalue = 1\n[journey.seed]\nparty = ["Vivi"]\n')
    _convert(p)
    assert _toml(p)["journey"] == [{"id": "a", "campaigns": ["aerie"], "save": 1}]
    plan = campaign.load_campaign(tmp_path / "aerie" / "campaign.toml")
    assert plan.entry_name == "HALL" and [r["flag"] for r in plan.journey["flags"]] == [11001, 11002]


def test_the_campaign_it_starts_in_comes_first(tmp_path):
    """A story begins in the first campaign of its row, and the old row could begin in any."""
    _aerie(tmp_path, HALL=DOOR.format(6100, 0))
    _village(tmp_path, WELL=DOOR.format(6000, 0))
    p = _write(tmp_path, '[[journey]]\nid = "a"\nname = "A"\ncampaigns = [\n  "aerie",\n  "village",\n]   # both\n'
                         'entry = { campaign = "village", field = 6101 }\n')
    conv = _convert(p)
    assert 'campaigns = ["village", "aerie"]   # both\n' in p.read_text(encoding="utf-8")
    plan = campaign.load_campaign(tmp_path / "village" / "campaign.toml")
    assert (plan.entry_name, plan.journey) == ("WELL", {"name": "A"})
    assert "that becomes the entry_field of this campaign (it was GATE)" in journeyconvert.report(conv)
    assert campaign.load_campaign(tmp_path / "aerie" / "campaign.toml").journey is None


@pytest.mark.parametrize("own, row, field, want, says", [
    (0, "", "LIFT", 0, False), (0, "entrance = 2\n", "LIFT", 2, False), (4, "entrance = 2\n", "LIFT", 2, False),
    (4, "", "LIFT", 4, True), (4, "entrance = 4\n", "LIFT", 4, False), (4, "", "YARD", 0, False), (4, "entrance = 0\n", "LIFT", 0, False)])
def test_the_entrance(tmp_path, own, row, field, want, says):
    """The row's own; where it names none, the campaign's, if it begins in the room that one is about."""
    f = _aerie(tmp_path) / "campaign.toml"
    text = f.read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("entry_entrance"))
    f.write_text(text.replace(line, f"entry_entrance = {own}   # where they stand"), encoding="utf-8")
    conv = _convert(_write(tmp_path, PLAIN.format("aerie", field) + row))
    assert f"entry_entrance = {want}   # where they stand\n" in f.read_text(encoding="utf-8")
    assert ("the player arrives by entrance 4" in journeyconvert.report(conv)) is says


def test_a_campaign_that_names_no_entrance_gets_the_line(tmp_path):
    f = _aerie(tmp_path) / "campaign.toml"
    text = "".join(ln for ln in f.read_text(encoding="utf-8").splitlines(True) if not ln.startswith("entry_entrance"))
    f.write_text(text, encoding="utf-8")
    _convert(_write(tmp_path, PLAIN.format("aerie", "YARD") + "entrance = 2\n"))
    plan = campaign.load_campaign(f)
    assert (plan.entry_name, plan.entry_entrance, plan.journey) == ("YARD", 2, {"name": "aerie"})


# ---------------------------------------------------------------- rows that stay
def test_a_row_into_a_single_room_stays(tmp_path):
    _aerie(tmp_path)
    bare = '[[journey]]\nid = "dali"\nname = "Dali"\nentry = 30840   # a room by itself\nset_scenario = 2600\n\n'
    p = _write(tmp_path, bare + PLAIN.format("aerie", "LIFT"))
    conv = _convert(p, keep_hub=True)
    assert [jid for jid, _why in conv.left] == ["dali"] and "leads into field 30840" in conv.left[0][1]
    assert p.read_text(encoding="utf-8") == ("format = 2\n\n" + HUB + bare + '[[journey]]\nid = "aerie"\ncampaigns = ["aerie"]\n'
                                             + f"save = 1   {journey.SAVE_SAYS}\n")


@pytest.mark.parametrize("second", [
    PLAIN.format("aerie", "YARD").replace('id = "aerie"', 'id = "late"'),
    '[[journey]]\nid = "late"\nname = "Late"\ncampaigns = ["village", "aerie"]\nentry = { campaign = "village", field = "GATE" }\n'])
def test_two_rows_with_one_campaign_both_stay(tmp_path, second):
    """A save has one place for a campaign's rooms, so it can be in one story only."""
    _aerie(tmp_path)
    _village(tmp_path, GATE=DOOR.format(6000, 0))
    conv = journeyconvert.plan(_write(tmp_path, PLAIN.format("aerie", "LIFT") + second), keep_hub=True)
    assert [jid for jid, _why in conv.left] == ["aerie", "late"] and conv.edits == []
    assert "the campaign 'aerie' is in the row 'late' too" in conv.left[0][1]


def test_a_start_with_nobody_stays(tmp_path):
    _aerie(tmp_path)
    conv = journeyconvert.plan(_write(tmp_path, PLAIN.format("aerie", "LIFT") + 'party_remove = ["zidane"]\n'), keep_hub=True)
    assert conv.edits == [] and "nobody is in the party" in conv.left[0][1]


def _own_card(root, card):
    f = _aerie(root) / "campaign.toml"
    f.write_text(f.read_text(encoding="utf-8").replace("\n[[field]]", f"\n[journey]\n{card}\n[[field]]", 1), encoding="utf-8")
    return f


@pytest.mark.parametrize("card, row, agree", [
    ('party = ["Zidane", "dagger"]\nscenario = 300\n', 'party_add = ["garnet"]\nset_scenario = 300\n', True),
    ('party = ["Zidane", "dagger"]\n', 'party_add = ["garnet"]\nset_scenario = 300\n', False),
    ('party = ["Zidane", "dagger"]\nscenario = 300\n', 'party_add = ["garnet"]\n', False),
    ('party = ["Zidane", "dagger"]\nscenario = 300\n', "", True),        # the row says nothing, so the card is the start
    ('flags = [{ flag = 11000 }]\n', 'set_flags = [{ flag = "lift_down", value = 1 }]\n', True),
])
def test_a_card_that_is_there_already(tmp_path, card, row, agree):
    f = _own_card(tmp_path, 'name = "The Sky Road"\n' + card)
    before = f.read_text(encoding="utf-8")
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT").replace('name = "aerie"', 'name = "Sky"') + row)
    conv = journeyconvert.plan(p, keep_hub=True)
    assert bool(conv.stories) is agree and bool(conv.left) is not agree
    if agree:
        journeyconvert.apply(conv)
        assert "the menu shows the name on the card, 'The Sky Road'" in journeyconvert.report(conv)
        assert _toml(p)["journey"] == [{"id": "aerie", "campaigns": ["aerie"], "save": 1}]
    else:
        assert "has a [journey] card already, and it starts the story in another way" in conv.left[0][1]
    assert f.read_text(encoding="utf-8") == before


def test_a_card_without_a_name_gets_the_one_in_the_menu(tmp_path):
    f = _own_card(tmp_path, "resume = false\n")
    conv = _convert(_write(tmp_path, PLAIN.format("aerie", "LIFT").replace('name = "aerie"', 'name = "Sky"')))
    assert campaign.load_campaign(f).journey == {"name": "Sky", "resume": False}
    said = journeyconvert.report(conv)
    said = said.split("The hub")[0]                       # rooms of your own have none of the game's flags to clear
    assert "it still starts anew at every pick" in said and "because" not in said and "story flags" not in said


def test_a_file_that_does_not_pass_its_check_is_not_touched(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "ROOF"))
    with pytest.raises(journeyconvert.NotYet, match="does not pass its check yet. Fix this first:\n  - ") as e:
        journeyconvert.plan(p)
    assert e.value.errors == journey.lint_manifest(journey.load_journeys(p))[0] != []         # for a list of its own


def test_two_stories_that_share_a_flag_have_to_be_settled_first(tmp_path, capsys):
    """The old rows started anew at every pick, so it did no harm. One save holds both now."""
    chest = '\n[[event]]\nzone = [[-100, -200], [100, -200], [100, -300], [-100, -300]]\ngil = 5\nflag = 11005\n'
    _aerie(tmp_path, HALL=chest)
    _village(tmp_path, WELL=chest)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT") + "\n" + PLAIN.format("village", "GATE"))
    before = _files(tmp_path)
    assert main(["convert-journey", str(p), "--apply"]) == 2
    out, err = capsys.readouterr()
    assert "Settle this first" in out and "the same story flag 11005" in out and "Nothing was written." in err
    assert _files(tmp_path) == before
    with pytest.raises(JourneyError, match="Settle this first"):
        journeyconvert.apply(journeyconvert.plan(p))


def test_what_the_check_will_say_then_is_said_before(tmp_path):
    """A story without a way home is worth a warning, and an old row has no need of one."""
    _aerie(tmp_path, LIFT='\n[startup]\nscenario = 10\n')
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT") + "set_scenario = 10\n")
    conv = journeyconvert.plan(p)
    assert conv.errors == [] and any("back to the hub" in w or "leads" in w for w in conv.warnings)
    assert conv.warnings[0] in journeyconvert.report(conv).partition("What `ff9mapkit lint-journey` will say then\n")[2]
    journeyconvert.apply(conv)
    now = journey.lint_manifest(journey.load_journeys(p))[1]
    assert set(conv.warnings) <= set(now)


def test_a_difference_is_only_what_the_conversion_makes(tmp_path):
    """The check runs in a copy without pictures and game files. What only the copy lacks is not reported."""
    _aerie(tmp_path, HALL='\n[music]\nsong = "nope.ogg"\n')
    (tmp_path / "aerie" / "LIFT" / "camera.bgx").write_text("x", encoding="utf-8")
    f = tmp_path / "aerie" / "LIFT" / "LIFT.field.toml"
    f.write_text(f.read_text(encoding="utf-8").replace("[camera]\n", '[camera]\nborrow = "camera.bgx"\n', 1), encoding="utf-8")
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT"))
    before = journey.lint_manifest(journey.load_journeys(p))[1]
    assert not any("camera.bgx" in w for w in before + journeyconvert.plan(p).warnings)


# ---------------------------------------------------------------- the hub's room
LOOK = ('entry_settle = "auto"\nprompt = "Which road?"\nstay_text = "None"\nplayer_model = 98\nnarrator = "Moggle"\n'
        'narrator_model = 212\ntext_block = 4500\nwords = { again = "Again?" }\nsavepoints = false\n')
DRESS = ('[[hub.props]]   # a light\nprop = "save_point"\npos = [300, 100]\n\n'
         '[[hub.ambient_npcs]]\narchetype = "moogle"\npos = [260, 150]\ndialogue = "Kupo!"\n\n')


def test_the_hub_becomes_a_room_that_looks_the_same(tmp_path):
    """Built from the table and from the room: the menu is written in another way and says the same, and the room knows
    whose picture it borrows."""
    _camera(tmp_path)
    bare = '[[journey]]\nid = "dali"\nname = "Dali"\nentry = 30840\nentrance = 2\nset_scenario = 2600\nparty_add = ["vivi"]\n\n'
    p = _write(tmp_path, LOOK + DRESS + bare)
    old = _play(p)
    raw = _toml(tmp_path / "hub.field.toml")
    conv = _convert(p)
    assert _toml(p) == {"hub": {"room": "H/h.field.toml", "words": {"again": "Again?"}, "savepoints": False},
                        "journey": _toml(p)["journey"]}
    room = _toml(tmp_path / "H" / "h.field.toml")
    assert room.pop("journey_menu") == {"npc": "Moggle", "prompt": "Which road?", "stay": "None"} and raw.pop("choice")
    assert (room["field"].pop("borrow_field"), room["field"].pop("hide_area_title")) == (950, True)
    assert room == raw and room["field"]["id"] == 4500 and room["player"]["model"] == 98 and len(room["npc"]) == 2
    assert "it becomes a room of yours, H/h.field.toml" in conv.hub[0] and not any("stood on the spot" in s for s in conv.hub)
    assert any("hub.field.toml beside the journeys.toml was the generated one" in s for s in conv.hub)
    said = (tmp_path / "H" / "h.field.toml").read_text(encoding="utf-8")
    assert "this file is yours" in said and "overwritten" not in said and "WORLD HUB" not in said
    new = _play(p)
    for g in (old, new):
        g.rooms[30840] = b"\x04"
        g.talk("Dali")
    assert old.shown == new.shown == [("Which road?", ["Dali", "None"])] and _start(old) == _start(new)
    assert _start(new)[:4] == (30840, 2, [ZIDANE, VIVI], 2600)


@pytest.mark.parametrize("line, at", [("player_spawn = [404, 127]\n", [404, 127]), ("", [0, 0]),
                                      ("player_spawn = [40, 50]\nnarrator_pos = [40, 50]\n", [40, 50])])
def test_a_narrator_on_the_players_spot_steps_aside(tmp_path, line, at):
    """The generated hub put the two on one spot when nobody said where the narrator stands."""
    p = tmp_path / "journeys.toml"
    p.write_text(HUB.replace("player_spawn = [404, 127]\nnarrator_pos = [600, 127]\n", line)
                 + '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n', encoding="utf-8", newline="\n")
    conv = _convert(p)
    room = _toml(tmp_path / "H" / "h.field.toml")
    assert room["player"]["spawn"] == at and room["npc"][0]["pos"] == [at[0] + 300, at[1]]
    assert "Stiltzkin stood on the spot where the player starts, and stands 300 east of it now" in conv.hub


def test_a_hub_that_can_not_be_built_yet_stays(tmp_path):
    _aerie(tmp_path)
    p = tmp_path / "journeys.toml"
    p.write_text('[hub]\nname = "H"\nid = 4500\n\n' + PLAIN.format("aerie", "LIFT"), encoding="utf-8")
    conv = _convert(p)
    assert "it stays as it is, because it can't be built yet: [hub] borrow_bg is required" in conv.hub[0]
    assert conv.stories and _toml(p)["hub"] == {"name": "H", "id": 4500}


def test_what_the_hub_still_lacks_is_one_sentence(tmp_path):
    """Some of the check's lines end in a full stop and some don't."""
    _aerie(tmp_path)
    p = tmp_path / "journeys.toml"
    p.write_text('[hub]\nname = "H"\nid = 4500\nborrow_bg = "GRGR_MAP420_GR_CEN_0"\narea = 21\ncamera = ""\nborrow_field = 0\n\n'
                 + PLAIN.format("aerie", "LIFT"), encoding="utf-8")
    (line,) = [ln for ln in journeyconvert.report(journeyconvert.plan(p)).splitlines() if "can't be built yet" in ln]
    assert "to cache it automatically; [hub] borrow_field 0 must be" in line
    assert line.endswith(".") and not line.endswith("..")


def test_words_and_savepoints_stay_with_the_file(tmp_path):
    text = HUB.rstrip("\n") + "\n# the save points are for the town\nsavepoints = false   # so none here\n\n" \
        '[hub.words]          # what it says\nhome = "Go back"\n\n' + "[[hub.props]]\nprop = \"tent\"\npos = [1, 2]\n\n"
    p = tmp_path / "journeys.toml"
    p.write_text(text + '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n', encoding="utf-8", newline="\n")
    _convert(p)
    assert p.read_text(encoding="utf-8") == (
        '[hub]\nroom = "H/h.field.toml"   # the hub is a room of yours: edit it like any other\n'
        "# the save points are for the town\nsavepoints = false   # so none here\n\n"
        '[hub.words]          # what it says\nhome = "Go back"\n\n[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')


def test_the_notes_about_the_hub_go_into_its_room(tmp_path):
    """Also the ones below the table, up to the one that stands right above the next."""
    head = "# My journeys.\n#\n#   ff9mapkit gen-hub journeys.toml\n"
    hub_ = '[hub]                 # the selector\nname = "H"            # a token\nid = 4500\nborrow_bg = "GRGR_MAP420_GR_CEN_0"\n' \
           'narrator_pos = [600, 127]   # 196 east\n\n# 152 is the least they need between them.\n\n'
    rows = '# The journeys.\n[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n\n'
    late = '# A light by the door.\n[[hub.props]]\nprop = "tent"\npos = [1, 2]\n# (a tent)\n'
    p = tmp_path / "journeys.toml"
    p.write_text(head + hub_ + rows + late, encoding="utf-8", newline="\n")
    conv = _convert(p)
    assert p.read_text(encoding="utf-8") == (
        head + '[hub]                 # the selector\nroom = "H/h.field.toml"   # the hub is a room of yours: edit it like '
        "any other\n\n" + rows.rstrip("\n") + "\n")
    room = (tmp_path / "H" / "h.field.toml").read_text(encoding="utf-8")
    notes = room.partition("# ---- what [hub] in journeys.toml said before it became this room ----\n")[2]
    for note in ("a token", "196 east", "152 is the least", "A light by the door", "(a tent)"):
        assert notes.count(note) == 1, note
    assert all(ln.startswith("#") for ln in notes.splitlines()) and _toml(tmp_path / "H" / "h.field.toml")["prop"]
    assert any("still speaks of gen-hub" in s for s in conv.hub)


def test_a_hub_without_notes_gets_no_block_of_them(tmp_path):
    p = _write(tmp_path, '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    conv = _convert(p)
    assert "said before" not in (tmp_path / "H" / "h.field.toml").read_text(encoding="utf-8")
    assert not any("gen-hub" in s or "you can delete it" in s for s in conv.hub)


def test_its_camera_comes_along(tmp_path):
    """A room may not read a file outside its own folder, so the camera beside the journeys.toml is copied."""
    _camera(tmp_path)
    p = _write(tmp_path, '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    conv = _convert(p)
    assert (tmp_path / "H" / "c.bgx").read_bytes() == (tmp_path / "c.bgx").read_bytes()
    assert "H/c.bgx (a copy of c.bgx)" in journeyconvert.report(conv) and not any("camera" in s for s in conv.hub)
    room = build.FieldProject.load(tmp_path / "H" / "h.field.toml")
    assert room.path(room.raw["camera"]["borrow"]).is_file() and build.validate(room) == []


@pytest.mark.parametrize("floor", [True, False])
@pytest.mark.parametrize("line", ["", "camera = \"{0}\"\n"])
def test_a_camera_from_the_kits_store_is_copied(tmp_path, monkeypatch, floor, line):
    """`extract-field` keeps one copy for every room, but a path into that store holds on this computer only. The floor is
    there for the build to check the room's people against."""
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "store"))
    store = provision.field_cache_dir(950)
    store.mkdir(parents=True)
    _camera(store)
    (store / "c.bgx").rename(store / "camera.bgx")
    if floor:
        (store / "walkmesh.bgi").write_bytes(b"floor")
    root = tmp_path / "home"
    root.mkdir()
    p = root / "journeys.toml"
    p.write_text(HUB.replace('camera = "c.bgx"\n', line.format("../store/fields/950/camera.bgx") + "borrow_field = 950\n")
                 + '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n', encoding="utf-8", newline="\n")
    conv = _convert(p)
    room = build.FieldProject.load(root / "H" / "h.field.toml")
    assert room.path(room.raw["camera"]["borrow"]) == (root / "H" / "camera.bgx").resolve()
    assert (root / "H" / "camera.bgx").read_bytes() == (store / "camera.bgx").read_bytes()
    assert (root / "H" / "walkmesh.bgi").exists() is floor
    said = journeyconvert.report(conv)
    assert "H/camera.bgx (a copy of field 950's, from the kit's store of what came out of your game)" in said
    assert ("H/walkmesh.bgi (a copy of" in said) is floor and "camera" not in " ".join(conv.hub)


def test_a_camera_that_is_nowhere_comes_with_the_next_deploy(tmp_path):
    """The kit knows which of the game's rooms a picture is of."""
    p = _write(tmp_path, '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    conv = _convert(p)
    assert "the next deploy gets the camera of its picture from your game" in conv.hub and conv.copies == []
    assert _toml(tmp_path / "H" / "h.field.toml")["camera"]["borrow"] == "camera.bgx"
    said = " ".join(conv.warnings + journey.lint_manifest(journey.load_journeys(p), rooms=True)[1])
    assert "field 30800" in said and "camera" not in said and "walkmesh" not in said


@pytest.mark.parametrize("line, says, name", [
    ("", "put it into H as c.bgx", "c.bgx"),
    ("borrow_field = 950\n", "put it into H as camera.bgx (`ff9mapkit extract-field 950` gets it from your game)", "camera.bgx")])
def test_the_camera_of_somebody_elses_picture_is_asked_for(tmp_path, monkeypatch, line, says, name):
    monkeypatch.setenv("FF9MAPKIT_DATA", str(tmp_path / "store"))
    p = tmp_path / "journeys.toml"
    p.write_text(HUB.replace("GRGR_MAP420_GR_CEN_0", "MY_OWN_PICTURE") + line + '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n',
                 encoding="utf-8", newline="\n")
    conv = _convert(p)
    assert f"it still needs the camera of the room whose picture it borrows: {says}" in conv.hub
    assert _toml(tmp_path / "H" / "h.field.toml")["camera"]["borrow"] == name


@pytest.mark.parametrize("room, at", [(None, "H/h.field.toml"), ("rooms/MyHub", "rooms/MyHub/myhub.field.toml"),
                                      ("den/lobby.field.toml", "den/lobby.field.toml"), ("lobby.field.toml", "lobby.field.toml")])
def test_where_the_room_goes(tmp_path, room, at):
    p = _write(tmp_path, '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    _convert(p, room=room)
    assert _toml(p)["hub"] == {"room": at}
    assert journey.lint_manifest(journey.load_journeys(p))[0] == []
    assert build.FieldProject.load(tmp_path / at).home.hub                # its menu finds the rows from there


@pytest.mark.parametrize("room", ["a/b/c/d.field.toml", "../elsewhere", "/tmp/elsewhere"])
def test_not_where_its_menu_would_find_no_journeys(tmp_path, room):
    root = tmp_path / "home"
    root.mkdir()
    p = _write(root, '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    with pytest.raises(JourneyError, match="Its menu is read from there"):
        journeyconvert.plan(p, room=room)


def test_nor_where_something_is(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT"))
    (tmp_path / "H").mkdir()
    (tmp_path / "H" / "h.field.toml").write_text("", encoding="utf-8")
    for room in (None, "aerie"):
        with pytest.raises(JourneyError, match="is taken. Say where the hub's room goes: --room NAME"):
            journeyconvert.plan(p, room=room)


def test_a_hub_that_is_a_room_already_is_left(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n')
    _convert(p)
    p.write_text(p.read_text(encoding="utf-8") + "\n" + PLAIN.format("aerie", "LIFT"), encoding="utf-8")
    conv = _convert(p)
    assert conv.hub == [] and [e.path.name for e in conv.edits] == ["journeys.toml", "campaign.toml"]


def test_only_the_rows_or_only_the_hub(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT"))
    a, b = journeyconvert.plan(p, keep_hub=True), journeyconvert.plan(p, keep_rows=True)
    assert a.stories and not a.hub and b.hub and not b.stories and not b.left
    assert journeyconvert.plan(p, keep_hub=True, keep_rows=True).edits == []


# ---------------------------------------------------------------- what it offers, in short and in full
OLD, NEW, SINGLE = PLAIN.format("aerie", "LIFT"), '[[journey]]\ncampaigns = ["village"]\n', '[[journey]]\nid = "x"\nname = "X"\nentry = 30800\n'


@pytest.mark.parametrize("rows, room, says", [
    (OLD, False, "home"), (OLD, True, "home"), (OLD + NEW, True, "home"),      # a story that could be remembered
    (NEW, False, "room"), (SINGLE, False, "room"), ("", False, "room"),        # none, but the hub is made anew each time
    (NEW, True, ""), (SINGLE, True, ""),
    (OLD + "\n" + OLD.replace('"aerie"', '"b"', 1), True, ""),                # two rows with one campaign both stay
])
def test_what_there_is_to_offer(tmp_path, rows, room, says):
    """For a button that says so. It has to agree with what the conversion then finds to do."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, SINGLE.replace('"x"', '"first"'))
    if room:
        _convert(p, keep_rows=True)
    p.write_text(p.read_text(encoding="utf-8").replace(SINGLE.replace('"x"', '"first"'), "") + "\n" + rows, encoding="utf-8")
    manifest = journey.load_journeys(p)
    assert (manifest.hub_room is not None) == room and journeyconvert.worth(manifest) == says
    if rows:
        assert bool(journeyconvert.plan(p).edits) == bool(says)


def test_the_check_says_where_a_start_belongs(tmp_path, capsys):
    """The card in the campaign is the place for it, and a row that still says it is told so, until it has moved."""
    _aerie(tmp_path)
    p = _write(tmp_path, OLD)
    for says in (True, False):
        assert main(["lint-journey", str(p)]) == 0
        assert (f"`ff9mapkit convert-journey {p}` shows how to move that onto a card" in capsys.readouterr().out) == says
        if says:
            _convert(p)


def test_a_slice_of_the_real_game_is_no_reason_for_a_home(tmp_path):
    """It starts anew at every pick, before and after."""
    f = _aerie(tmp_path) / "campaign.toml"
    p = _write(tmp_path, OLD)
    assert journeyconvert.worth(journey.load_journeys(p)) == "home"
    f.write_text(f.read_text(encoding="utf-8").replace("[campaign]\n", "[campaign]\nverbatim = true\n", 1), encoding="utf-8")
    assert journeyconvert.worth(journey.load_journeys(p)) == "room"


@pytest.mark.parametrize("rows", [
    PLAIN.format("aerie", "NOT_YET"),                                         # a room that is not made yet
    '[[journey]]\nid = "a"\nname = "A"\ncampaigns = ["b"]\nentry = { campaign = "b", field = "X" }\n',      # nor a campaign
    '[[journey]]\nid = "a"\nname = "A"\ncampaigns = ["aerie"]\n',            # nor a start
])
def test_a_plan_with_nothing_built_yet_is_offered_nothing(tmp_path, rows):
    _aerie(tmp_path)
    p = _write(tmp_path, rows)
    manifest = journey.load_journeys(p)
    assert journeyconvert.worth(manifest) == ("room" if manifest.journeys[0].card is not None else "")
    p.write_text(rows, encoding="utf-8")                                      # and without a hub there is none to change
    assert journeyconvert.worth(journey.load_journeys(p)) == ""


def test_the_report_in_parts_is_the_whole_report(tmp_path):
    _aerie(tmp_path)
    conv = journeyconvert.plan(_write(tmp_path, OLD + "\n" + SINGLE))
    parts = journeyconvert.sections(conv)
    assert [h for h, _says in parts] == ["aerie", journeyconvert.THE_HUB, journeyconvert.LEFT, journeyconvert.FILES,
                                         journeyconvert.THEN]
    text = journeyconvert.report(conv).splitlines()
    assert text == [line for h, says in parts for line in (h, *(f"  - {s}" for s in says))]
    assert dict(parts)[journeyconvert.FILES][0] == "journeys.toml" and all(says for _h, says in parts)
    conv.edits, conv.stories, conv.warnings = [], [], []
    assert journeyconvert.report(conv).splitlines()[:2] == ["There is nothing to change.", journeyconvert.THE_HUB]


# ---------------------------------------------------------------- the files
@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_what_it_does_not_touch_keeps_its_bytes(tmp_path, eol):
    f = _aerie(tmp_path) / "campaign.toml"
    p = _write(tmp_path, "# The journeys.\n" + ROW + "\n\n[[flag]]\nname = \"met\"\nindex = 12000\n\n\n")
    old = {}
    for path in (p, f):
        path.write_bytes(path.read_bytes().replace(b"\n", eol.encode()))
        old[path] = path.read_bytes().decode().splitlines(True)
    _convert(p)
    gone = {path: [ln[2:].strip() for ln in difflib.ndiff(was, path.read_bytes().decode().splitlines(True)) if ln[0] == "-"]
            for path, was in old.items()}
    assert gone[f] == ['entry_field     = "LIFT"', "entry_entrance  = 0"]
    stays = ('id = "sky"', "campaigns", "exits", "[journey.seed]", "inventory", "[[journey]]")
    assert gone[p] == [ln for ln in HUB.splitlines()[1:] if ln] + [ln.strip() for ln in ROW.splitlines() if not ln.startswith(stays)]
    for path in old:
        assert path.read_bytes().count(b"\n") == path.read_bytes().count(eol.encode())
    assert p.read_bytes().startswith(b"format = 2" + eol.encode() * 2 + b"[hub]" + eol.encode())
    assert p.read_bytes().endswith(b"index = 12000" + eol.encode() * 3)


def test_the_old_files_are_kept_beside_the_new(tmp_path):
    cdir = _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    before = {f: f.read_bytes() for f in (p, cdir / "campaign.toml")}
    written, kept = journeyconvert.apply(journeyconvert.plan(p))
    assert [f.name for f in written] == ["journeys.toml", "campaign.toml", "h.field.toml"]
    assert [f.read_bytes() for f in kept] == list(before.values()) and all(".toml.bak-" in f.name for f in kept)


@pytest.mark.parametrize("fails_at", range(1, 7))
def test_a_write_that_fails_half_way_leaves_everything_as_it_was(tmp_path, monkeypatch, fails_at):
    """The three files and the two copies of the old ones, and the camera: whichever of them can't be written."""
    _aerie(tmp_path)
    _camera(tmp_path)
    p = _write(tmp_path, ROW)
    conv, before, n = journeyconvert.plan(p), _files(tmp_path), 0

    def failing(real):
        def write(*a, **kw):
            nonlocal n
            n += 1
            if n == fails_at:
                raise PermissionError("in use")
            return real(*a, **kw)
        return write
    monkeypatch.setattr(fsutil, "atomic_write_text", failing(fsutil.atomic_write_text))
    monkeypatch.setattr(journeyconvert.shutil, "copyfile", failing(journeyconvert.shutil.copyfile))
    with pytest.raises(JourneyError, match="nothing was changed: in use"):
        journeyconvert.apply(conv)
    assert _files(tmp_path) == before and not (tmp_path / "H").exists() and n >= fails_at


def test_a_file_that_can_not_be_put_back_is_named(tmp_path, monkeypatch):
    _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    conv, real = journeyconvert.plan(p), fsutil.atomic_write_text

    def write(path, text, **kw):
        if Path(path).name == "h.field.toml":
            monkeypatch.setattr(fsutil, "atomic_write_text", lambda path, *a, **kw: locked(path))
            raise PermissionError("in use")
        real(path, text, **kw)

    def locked(path):
        raise PermissionError(f"{path} in use")
    before = p.read_text(encoding="utf-8")
    monkeypatch.setattr(fsutil, "atomic_write_text", write)
    with pytest.raises(JourneyError, match="These could not be put back: .*journeys.toml") as e:
        journeyconvert.apply(conv)
    assert "ends in .bak-" in str(e.value) and "nothing was changed" not in str(e.value)
    (old,) = tmp_path.glob("journeys.toml.bak-*")
    assert old.read_text(encoding="utf-8") == before


def test_a_result_that_does_not_pass_is_taken_back(tmp_path, monkeypatch):
    _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    conv, before = journeyconvert.plan(p), _files(tmp_path)
    monkeypatch.setattr(journey, "lint_manifest", lambda *a, **kw: (["no good"], []))
    with pytest.raises(JourneyError, match="(?s)nothing was changed: the result does not pass its check.*no good"):
        journeyconvert.apply(conv)
    assert _files(tmp_path) == before


def test_a_file_that_changed_in_the_meantime_is_not_overwritten(tmp_path):
    cdir = _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    conv = journeyconvert.plan(p)
    with open(cdir / "campaign.toml", "a", encoding="utf-8") as fh:
        fh.write("# more\n")
    before = _files(tmp_path)
    with pytest.raises(JourneyError, match="campaign.toml is not as it was"):
        journeyconvert.apply(conv)
    assert _files(tmp_path) == before


def test_a_file_it_can_not_edit_safely_is_refused(tmp_path):
    _aerie(tmp_path)
    p = _write(tmp_path, 'journey = [{ id = "a", name = "A", campaigns = ["aerie"], entry = { campaign = "aerie", '
                         'field = "LIFT" } }]\n', name="x.toml")
    body = p.read_text(encoding="utf-8")
    row = body[len(HUB):]
    p.write_text(row + "\n" + HUB, encoding="utf-8")
    with pytest.raises(JourneyError, match="can't be edited safely here"):
        journeyconvert.plan(p, keep_hub=True)


def test_every_toml_file_of_the_repo_reads_as_the_statements_it_has():
    """The line reader against the real parser: without an edit a file keeps its bytes, and its statements alone say all
    that it says."""
    names = subprocess.run(["git", "ls-files", "*.toml"], capture_output=True, text=True, cwd=REPO).stdout.split("\n")
    seen = 0
    for name in names:
        if not name or not (REPO / name).is_file():
            continue
        with open(REPO / name, encoding="utf-8", newline="") as fh:
            text = fh.read()
        try:
            says = tomllib.loads(text)
        except tomllib.TOMLDecodeError:                                  # a template with blanks to fill in
            continue
        doc = tomltext.Doc(text)
        assert doc.result() == text, name
        alone = "".join("".join(doc.lines[t.start:t.code]) for t in doc.items)
        assert tomllib.loads(alone) == says, name
        seen += len(doc.items)
    assert seen > 10000 or not names[0]


# ---------------------------------------------------------------- the command
def test_the_command_shows_first_and_writes_when_told(tmp_path, capsys):
    _aerie(tmp_path)
    p = _write(tmp_path, ROW)
    before = _files(tmp_path)
    assert main(["convert-journey", str(p), "--diff"]) == 0
    said = capsys.readouterr().out
    assert _files(tmp_path) == before and "DRY RUN -- nothing was written" in said
    assert '-entry = { campaign = "aerie", field = "YARD" }' in said and '+party = ["vivi", "freya"]' in said
    assert "party vivi, freya, story 300, 2 flags, 1 word" in said and "aerie/campaign.toml" in said
    assert main(["convert-journey", str(p), "--keep-hub", "--keep-rows"]) == 0
    assert capsys.readouterr().out == "There is nothing to change.\n"
    assert main(["convert-journey", str(p), "--apply", "--room", "DEN"]) == 0
    said = capsys.readouterr().out
    assert "wrote 3 file(s)." in said and "journeys.toml.bak-" in said and (tmp_path / "DEN" / "den.field.toml").is_file()
    assert main(["convert-journey", str(p)]) == 0
    assert capsys.readouterr().out == "There is nothing to change.\n"


def test_the_command_says_what_is_wrong(tmp_path, capsys):
    assert main(["convert-journey", str(tmp_path / "journeys.toml")]) == 2
    p = _write(tmp_path, PLAIN.format("aerie", "LIFT"))
    assert main(["convert-journey", str(p)]) == 2
    assert "campaign folder 'aerie': no campaign.toml" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["ff9mapkit/examples/world_hub/journeys.toml",
                                  "studies/overworld-topography/southern-ring/journeys.toml"])
def test_the_hubs_of_the_repo_convert(tmp_path, name):
    p = tmp_path / "journeys.toml"
    p.write_bytes((REPO / name).read_bytes())
    rows = _toml(p)["journey"]
    conv = _convert(p)
    assert _toml(p)["journey"] == rows and len(conv.left) == len(rows) and conv.warnings == conv.errors == []
    assert journey.load_journeys(p).hub["id"] in (4500, 4600)

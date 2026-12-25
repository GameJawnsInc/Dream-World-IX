"""A campaign says itself how its story starts: the [journey] table of its campaign.toml, its start card.

A [[journey]] row that names campaigns and no `entry` is a STORY of the hub. Its name, first room and start are read from
its first campaign, and one save keeps the player's place in it (ff9mapkit.home). All pure: hand-made campaigns, no game
install; test_home.py plays the scripts through."""
from __future__ import annotations

import tomllib

import pytest

from ff9mapkit import build, campaign, extract, flags, home, journey, journeystart, stamp
from ff9mapkit.cli import main
from ff9mapkit.content import behavior
from ff9mapkit.eb import EbScript

from ._ebengine import Engine
from ._playthrough import Game
from .test_campaign import _synthetic_result
from .test_journey_doors import BODY, DOOR, _install
from .test_journeystart import _campaign, _script, _write

CARD = ('\n[journey]\nname = "Highgale Heights"\nblurb = "Two knights and a very old lift."\n'
        'party = ["freya", "steiner"]\nscenario = 300\nflags = [{ flag = "lift_down", value = 1 }]\n'
        'words = [{ byte = 1200, value = 5 }]\n')
HUB_ID, ZIDANE, VIVI, GARNET, STEINER, FREYA = 4500, 0, 1, 2, 3, 4


def _with_card(cdir, card=CARD):
    """Put a start card into a campaign's file, written by hand below its [campaign] table."""
    p = cdir / "campaign.toml"
    head, sep, rest = p.read_text(encoding="utf-8").partition("\n[[field]]")
    p.write_text(head + "\n" + card + sep + rest, encoding="utf-8", newline="\n")
    return cdir


def _aerie(root, card=CARD, *, extra=None, rooms=("LIFT", "YARD", "HALL")):
    return _with_card(_campaign(root, "aerie", 6000, list(rooms), flags=[{"name": "lift_down", "index": 11000}],
                                extra={r: BODY + (extra or {}).get(r, "") for r in rooms}), card)


def _village(root, card="", **kw):
    cdir = _campaign(root, "village", 6100, ["GATE", "WELL"], extra={"GATE": BODY, "WELL": BODY}, **kw)
    return _with_card(cdir, card) if card else cdir


ROWS = '[[journey]]\ncampaigns = ["aerie"]\n\n[[journey]]\ncampaigns = ["village"]\n'


def _lint(path, **kw):
    return journey.lint_manifest(journey.load_journeys(path), **kw)


def _stub(monkeypatch, body=b"\x04"):
    monkeypatch.setattr(build, "build_script", lambda *a, **k: _script(body))      # needs the game's blank room


def _rooms(dist) -> dict:
    """``{field id: its Main_Init}`` of a built mod."""
    ids = dict(reversed(line.split()[1:2] + [line.split()[4]]) for line in
               (dist / "DictionaryPatch.txt").read_text(encoding="utf-8").splitlines() if line.startswith("FieldScene"))
    out = {}
    for p in dist.rglob("EVT_*.eb.bytes"):
        script = EbScript.from_bytes(p.read_bytes())
        func = script.entry(0).func_by_tag(0)
        out[int(ids[p.name.split(".")[0][4:]])] = script.data[func.abs_start:func.abs_end]
    return out


# ---------------------------------------------------------------- the table
def test_the_card_is_read_with_every_key():
    card = journeystart.read_card({"name": "A", "blurb": "b", "party": ["freya", 13], "scenario": 300,
                                   "flags": {"flag": 8720, "value": 1}, "words": [{"byte": 1200, "value": 5}], "resume": False,
                                   "start_over": False}, "x")
    assert (card.name, card.blurb, card.resume, card.start_over, card.unread) == ("A", "b", False, False, [])
    assert card.start == journeystart.Start(300, [{"flag": 8720, "value": 1}], [{"byte": 1200, "value": 5}], ["freya", 13])
    got, wrong = journeystart.resolve_card(card)
    assert wrong == [] and got == home.Card((FREYA, 13), 300, ((8720, 1),), ((1200, 5),))


def test_an_empty_card_is_zidane_at_story_0():
    card = journeystart.read_card({}, "x")
    assert (card.resume, card.start_over) == (None, True)
    assert journeystart.resolve_card(card) == (home.Card((ZIDANE,)), [])


def test_the_story_point_may_be_an_area_name():
    beat = flags.resolve_scenario("Dali")
    assert beat > 0 and journeystart.read_card({"scenario": "Dali"}, "x").start.scenario == beat


@pytest.mark.parametrize("line, says", [
    ('party = ["Vaan"]', "unknown party member 'Vaan'"),
    ('party = ["zidane", "vivi", "garnet", "steiner", "freya"]', "four people walk together at most (got 5)"),
    ('party = ["vivi", 1]', "it names somebody twice"),
    ('scenario = 99999', "scenario 99999 out of range"),
    ('flags = [{ flag = "nope" }]', "unknown flag name 'nope'"),
    ('words = [{ byte = 2047, value = 1 }]', "byte = 0-2046"),
])
def test_a_wrong_value_in_a_card_is_a_sentence(tmp_path, capsys, line, says):
    _aerie(tmp_path, f"\n[journey]\n{line}\n")
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    assert main(["lint-journey", str(p)]) == 2
    err = capsys.readouterr().err
    assert says in err and "'aerie'" in err


@pytest.mark.parametrize("line, says", [
    ('party = [["vivi"]]', "party must be a list of"), ('scenario = "the moon"', "the moon"),
    ('scenario = true', "scenario must be a whole number"), ('flags = [2647]', "flags must be a list of"),
    ('name = 5', "name must be text"), ('resume = "yes"', "resume must be true or false"),
])
def test_a_wrong_shape_in_a_card_is_a_sentence_too(tmp_path, capsys, line, says):
    _aerie(tmp_path, f"\n[journey]\n{line}\n")
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    assert main(["lint-journey", str(p)]) == 2
    err = capsys.readouterr().err
    assert says in err and "[journey] in aerie/campaign.toml" in err


def test_a_key_nothing_reads_is_reported_with_where_it_goes(tmp_path):
    _aerie(tmp_path, CARD + 'party_add = ["vivi"]\nblurp = "typo"\n')
    _errors, warnings = _lint(_write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\nblurb = "here"\n'))
    said = "\n".join(warnings)
    assert "blurp" in said and "party_add" in said and "'blurb'" in said.replace('"', "'")


# ---------------------------------------------------------------- campaign.toml keeps it
def test_the_card_survives_every_way_the_file_is_written(tmp_path):
    cdir = _aerie(tmp_path)
    plan = campaign.load_campaign(cdir / "campaign.toml")
    card = plan.journey
    assert card["party"] == ["freya", "steiner"] and plan.flags
    text = campaign.render_campaign_toml(plan)
    (cdir / "campaign.toml").write_text(text, encoding="utf-8")
    assert campaign.load_campaign(cdir / "campaign.toml").journey == card
    assert campaign.render_campaign_toml(campaign.load_campaign(cdir / "campaign.toml")) == text
    campaign.set_shared_flags(plan, cdir, [{"name": "x", "index": 11001}])
    assert campaign.load_campaign(cdir / "campaign.toml").journey == card


def test_a_campaign_without_a_card_is_written_as_before(tmp_path):
    plan = campaign.load_campaign(_village(tmp_path) / "campaign.toml")
    assert plan.journey is None and "journey" not in campaign.render_campaign_toml(plan)


def _start(text, *, room="LIFT", entrance=0, **card):
    after = campaign.set_start(text, room=room, entrance=entrance, card=card)
    return after, tomllib.loads(after)


def test_the_start_is_changed_in_the_file_and_nothing_else_is(tmp_path):
    p = _aerie(tmp_path) / "campaign.toml"
    text = p.read_text(encoding="utf-8").replace('party = ["freya", "steiner"]', 'party = ["freya", "steiner"]   # the knights')
    before = tomllib.loads(text)
    assert _start(text, party=["freya", "steiner"], blurb="Two knights and a very old lift.", resume=None) == (text, before)
    after, says = _start(text, party=["vivi"], resume=False, blurb=None, name="Highgale Heights")
    assert says["journey"] == {"name": "Highgale Heights", "party": ["vivi"], "scenario": 300, "resume": False,
                               "flags": [{"flag": "lift_down", "value": 1}], "words": [{"byte": 1200, "value": 5}]}
    assert 'party = ["vivi"]   # the knights\n' in after and "blurb" not in after
    assert {k: v for k, v in says.items() if k != "journey"} == {k: v for k, v in before.items() if k != "journey"}
    gone, says = _start(text, **{key: None for key in journeystart.CARD_KEYS})
    assert says["journey"] == {} and "\n[journey]\n" in gone, "the table stands for `a story starts here`, so it stays"
    odd = text.replace('entry_field     = "LIFT"', "entry_field     = 'LIFT'").replace("entry_entrance  = 0\n", "")
    odd = odd.replace("scenario = 300", "scenario = 0x12C")            # what says the same keeps the way it is written
    assert "'LIFT'" in odd and "entry_entrance" not in odd and "0x12C" in odd
    assert _start(odd, scenario=300, party=["vivi"])[0] == odd.replace('["freya", "steiner"]', '["vivi"]')
    after, says = _start(text, room="YARD", entrance=2)
    assert (says["campaign"]["entry_field"], says["campaign"]["entry_entrance"]) == ("YARD", 2)
    assert _start(after)[1] == before


def test_a_campaign_gets_a_card_where_one_belongs(tmp_path):
    p = _village(tmp_path) / "campaign.toml"
    text = p.read_text(encoding="utf-8")
    assert _start(text, room="GATE", name=None, party=None) == (text, tomllib.loads(text)), "nothing to say, so no table"
    after, says = _start(text, room="GATE", name="Black Lantern", party=["vivi", 13])
    assert says["journey"] == {"name": "Black Lantern", "party": ["vivi", 13]}
    assert after.index("[campaign]") < after.index("# The story that starts here") < after.index("[journey]") < after.index(
        "[[field]]") and "\n\n\n" not in after
    p.write_text(after, encoding="utf-8")
    assert campaign.render_campaign_toml(campaign.load_campaign(p)).count("# The story that starts here") == 1
    with pytest.raises(campaign.CampaignError, match="can't be edited safely here.*JOURNEYS_OLDER.md says what to change by hand"):
        _start(text.replace("[campaign]", "journey.name = 'a'\n[campaign]", 1), room="GATE", party=["vivi"])


def test_forking_again_keeps_the_card_and_the_shared_flags(tmp_path, monkeypatch):
    """Both were written by hand, and no walk through the game's doors finds them."""
    monkeypatch.setattr(extract, "write_native_project", lambda donor, mdir, *, name, **k: ({}, mdir / f"{name}.field.toml"))
    fork = dict(id_base=6000, name="ICE", mod_folder="FF9CustomMap-ice", verbatim=True)
    plan = campaign.write_campaign(_synthetic_result(), tmp_path, **fork)
    assert plan.journey is None and plan.flags == []
    plan.journey, plan.flags = {"name": "Ice", "scenario": 2400}, [{"name": "lift_down", "index": 11000}]
    campaign.write_campaign(_synthetic_result(), tmp_path, prior_plan=plan, **fork)
    again = campaign.load_campaign(tmp_path / "campaign.toml")
    assert again.journey == {"name": "Ice", "scenario": 2400} and again.flags == plan.flags


def test_a_campaign_made_anew_over_an_old_one_can_keep_them(tmp_path):
    cdir = _aerie(tmp_path)
    card = campaign.load_campaign(cdir / "campaign.toml").journey
    campaign.new_campaign("aerie", "FF9CustomMap-aerie", cdir, on_existing="preserve")
    kept = campaign.load_campaign(cdir / "campaign.toml")
    assert kept.journey == card and kept.flags == [{"name": "lift_down", "index": 11000}] and kept.members == []


def test_two_brackets_are_refused_where_one_story_starts(tmp_path):
    cdir = _village(tmp_path)
    with (cdir / "campaign.toml").open("a", encoding="utf-8") as f:
        f.write('\n[[journey]]\nname = "x"\n')
    with pytest.raises(campaign.CampaignError, match=r"Write \[journey\]"):
        campaign.load_campaign(cdir / "campaign.toml")


# ---------------------------------------------------------------- a row that names no entry
def test_a_story_takes_its_name_its_room_and_its_start_from_the_campaign(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    m = journey.load_journeys(_write(tmp_path, ROWS))
    a, v = m.journeys
    assert (a.id, a.name, a.number, a.entry.campaign, a.entry.field) == ("aerie", "Highgale Heights", 1, "aerie", "LIFT")
    assert (v.id, v.name, v.number, v.entry.field) == ("village", "village", 2, "GATE")
    plans = journey.load_campaign_plans(m)
    one, two = journey.Home(m, plans).stories
    assert one.card == home.Card((FREYA, STEINER), 300, ((11000, 1),), ((1200, 5),))
    assert (one.entry, one.rooms, one.blurb, one.resume) == (6000, ((6000, 6002),), "Two knights and a very old lift.", True)
    assert two.card == home.Card() and two.rooms == ((6100, 6101),)
    said = journey.render_journey_plan(m)
    assert "party freya, steiner, story 300, 1 flag, 1 word" in said and "goes on where the player left it" in said


def test_the_files_checks_pass_and_say_what_a_missing_card_means(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    errors, warnings = _lint(_write(tmp_path, ROWS))
    assert errors == [] and len(warnings) == 4
    assert "the player walks as him in LIFT, YARD, HALL" in warnings[0]                      # the party is Freya and Steiner
    assert "campaign 'village' has no [journey] table" in warnings[1] and "Zidane alone" in warnings[1]
    assert all("none of its rooms leads back to the hub" in w for w in warnings[2:])


@pytest.mark.parametrize("room, says, when", [
    ('\n[party]\nremove = ["zidane"]\nadd = ["Freya", "steiner"]\n', '`party = ["freya", "steiner"]`', "every time"),
    ('\n[party]\nadd = ["Ondine"]\n\n[[playable]]\nid = 13\nname = "Ondine"\nborrow = "vivi"\n', '`party = ["zidane", "ondine"]`',
     "every time"),
    ("\n[startup]\nscenario = 2600\nonce = 8900\n", "`scenario = 2600`", "the first time"),
    ('\n[startup]\nscenario = "Ice Cavern"\nonce = 8900\n\n[party]\nadd = ["vivi"]\n',
     '`party = ["zidane", "vivi"]` and `scenario = 2500`', "every time"),
])
def test_without_a_card_the_first_room_says_how_the_story_starts(tmp_path, room, says, when):
    """Such a campaign ran by itself before it had a hub: 'Zidane alone' would be wrong, and the card can take it over."""
    _aerie(tmp_path, card="", extra={"LIFT": room})
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    said = [w for w in _lint(p)[1] if "has no [journey] table" in w]
    assert len(said) == 1 and "Zidane alone" not in said[0]
    assert f"as its first room LIFT sets it, {when} somebody walks in" in said[0] and f"table with {says}:" in said[0]
    card = "\n[journey]\n" + says.replace("` and `", "\n").strip("`") + "\n"
    _with_card(tmp_path / "aerie", card)                    # what it says to write is enough
    assert not [w for w in _lint(p)[1] if "[journey] table" in w or "sets its own starting state" in w]


@pytest.mark.parametrize("room", ['\n[party]\nadd = ["zidane"]\n', "\n[startup]\nflags = [{ flag = 11000 }]\n",
                                  '\n[party]\nremove = ["zidane"]\n'])
def test_a_first_room_that_no_card_would_say_more_about(tmp_path, room):
    _aerie(tmp_path, card="", extra={"LIFT": room})
    said = [w for w in _lint(_write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n'))[1] if "has no [journey] table" in w]
    assert len(said) == 1 and "to say how it starts" in said[0]


@pytest.mark.parametrize("line", ['set_scenario = 5', 'party_add = ["vivi"]', 'entrance = 2',
                                  '[journey.seed]\nparty = ["vivi"]'])
def test_a_start_on_a_row_without_an_entry_is_an_error(tmp_path, line):
    """Left alone it would be ignored without a word."""
    _aerie(tmp_path)
    errors, _w = _lint(_write(tmp_path, f'[[journey]]\ncampaigns = ["aerie"]\n{line}\n'))
    assert len(errors) == 1 and "[journey] in aerie/campaign.toml" in errors[0] and "Move it there" in errors[0]


def test_a_row_with_neither_says_both_ways(tmp_path):
    with pytest.raises(journey.JourneyError, match="'campaigns'"):
        journey.load_journeys(_write(tmp_path, '[[journey]]\nid = "a"\n'))


def test_a_campaign_in_two_stories_is_an_error(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie", "village"]\n\n[[journey]]\ncampaigns = ["village"]\n')
    assert [e for e in _lint(p)[0] if "is in two stories, 'aerie' and 'village'" in e]


@pytest.mark.parametrize("row, why", [
    ('[[journey]]\nid = "s"\ncampaigns = ["aerie"]\nentry = { campaign = "aerie", field = "LIFT" }\n', "has an `entry`"),
    ('[[journey]]\ncampaigns = ["village", "aerie"]\n', "not the first campaign"),
])
def test_a_card_that_no_row_uses_is_reported(tmp_path, row, why):
    _aerie(tmp_path)
    _village(tmp_path, "\n[journey]\n")
    assert [w for w in _lint(_write(tmp_path, row))[1] if "campaign 'aerie': its [journey] table has no effect" in w and why in w]


def test_more_stories_than_a_save_keeps(tmp_path):
    _aerie(tmp_path)
    blank = '[[journey]]\nid = "r{0}"\nentry = {1}\n\n'
    p = _write(tmp_path, "".join(blank.format(i, 100 + i) for i in range(home.MAX_STORIES)) + '[[journey]]\ncampaigns = ["aerie"]\n')
    assert [e for e in _lint(p)[0] if f"row {home.MAX_STORIES + 1} of the file" in e]


@pytest.mark.parametrize("line, says", [('words = { stay = 5 }', "each one is a text"),
                                        ('words = { stya = "Bleib" }', "nothing reads 'stya'")])
def test_the_hubs_own_words(tmp_path, line, says):
    _aerie(tmp_path)
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    p.write_text(p.read_text(encoding="utf-8").replace("\n\n[[journey]]", f"\n{line}\n\n[[journey]]", 1), encoding="utf-8")
    assert [x for x in sum(_lint(p), []) if says in x]


# ---------------------------------------------------------------- numbers of its own, below the records
def test_the_windows_end_below_the_records(tmp_path):
    _aerie(tmp_path)
    _village(tmp_path)
    m = journey.load_journeys(_write(tmp_path, ROWS))
    assert journey._ceiling(m.journeys) == home.Record(2).base * 8 == home.floor(2)
    assert journey._ceiling([]) == flags.KIT_STANDING_FLOOR
    fits = (home.floor(2) - flags.FIRST_SAFE_FLAG) // 3
    for per_room, said in ((fits, []), (fits + 1, ["keeps the player's place in each story"])):
        plan = campaign.load_campaign(tmp_path / "aerie" / "campaign.toml")
        plan.flags_per_field, plan.flags = per_room, []
        (tmp_path / "aerie" / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
        found = [e for e in _lint(_write(tmp_path, '[[journey]]\nid = "x"\nentry = 100\n\n[[journey]]\ncampaigns = ["aerie"]\n'),
                                  deep=False)[0] if "flags up to" in e]
        assert [s in e for s in said for e in found] == [True] * len(said) and len(found) == len(said)


def test_a_story_that_needs_all_the_flags(tmp_path):
    """What the error says to do works: a row with an `entry` in a journeys.toml of its own. Beside a story whose place is
    kept it would not help."""
    _aerie(tmp_path, card="")
    _village(tmp_path)
    plan = campaign.load_campaign(tmp_path / "aerie" / "campaign.toml")
    plan.flags_per_field, plan.flags = (flags.KIT_STANDING_FLOOR - flags.FIRST_SAFE_FLAG) // 3, []
    (tmp_path / "aerie" / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    story, other = ROWS.split("\n\n")
    entry = story + '\nid = "aerie"\nname = "A"\nentry = { campaign = "aerie", field = "LIFT" }\n'
    for rows, wrong in ((story, True), (f"{entry}\n{other}", True), (entry, False)):
        errors = _lint(_write(tmp_path, rows), deep=False)[0]
        assert bool([e for e in errors if "a journeys.toml of its own whose row has an `entry`" in e]) is wrong
        assert wrong or errors == []


def test_two_stories_never_share_their_flags(tmp_path):
    """Between journeys that start anew at every pick it is a warning. Here one save holds both."""
    for name, base in (("aerie", 6000), ("village", 6100)):
        cdir = _campaign(tmp_path, name, base, [f"{name}_{i}".upper() for i in range(50)])
        assert cdir
    errors, _w = _lint(_write(tmp_path, ROWS), deep=False)
    assert [e for e in errors if "the story flags run out" in e and "'aerie', 'village'" in e]


@pytest.mark.parametrize("how", ["shared", "file", "room"])
def test_a_flag_among_the_records_is_an_error(tmp_path, how):
    idx, top = home.Record(1).under_way, ""
    extra = {"LIFT": f'\n[[event]]\nzone = [[-10, -200], [10, -200], [10, -210], [-10, -210]]\nset_flag = [{idx}, 1]\n'
                     f'message = "x"\nflag = 8713\n'} if how == "room" else {}
    cdir = _aerie(tmp_path, extra=extra)
    if how == "shared":
        campaign.set_shared_flags(campaign.load_campaign(cdir / "campaign.toml"), cdir, [{"name": "lift_down", "index": idx}])
    if how == "file":
        top = f'\n[[flag]]\nname = "all"\nindex = {idx}\n'
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n' + top)
    assert [e for e in _lint(p)[0] if str(idx) in e and "place in each story" in e]


def test_a_campaign_in_a_story_has_one_set_of_numbers(tmp_path, monkeypatch):
    """Whichever command builds it: a save keeps the player's place in it."""
    _stub(monkeypatch)
    _aerie(tmp_path)
    _village(tmp_path)
    m = journey.load_journeys(_write(tmp_path, ROWS))
    step = journey.build_deploy_plan(m).campaign_steps[1]
    by_deploy = campaign.build_campaign(step.campaign_path, out=tmp_path / "a", flag_base=step.flag_base,
                                        own_text_blocks=True, joined=step.joined)
    alone = campaign.build_campaign(tmp_path / "village" / "campaign.toml", out=tmp_path / "b")
    a, b = (stamp.read(tmp_path / x) for x in "ab")
    assert a["members"] == b["members"] and a["members"][0]["story"] == 2
    assert a["members"][0]["flag_lo"] == step.flag_base != 8712 and by_deploy and alone
    assert _rooms(tmp_path / "a") == _rooms(tmp_path / "b")


# ---------------------------------------------------------------- what the rooms do
def _story_game(tmp_path, monkeypatch, *, adopt=False):
    _stub(monkeypatch)
    _aerie(tmp_path)
    _village(tmp_path)
    p = _write(tmp_path, ROWS)
    m = journey.load_journeys(p)
    rooms = {}
    for i, step in enumerate(journey.build_deploy_plan(m).campaign_steps):
        campaign.build_campaign(step.campaign_path, out=tmp_path / f"d{i}", flag_base=step.flag_base,
                                own_text_blocks=True, joined=step.joined, adopt=adopt and not i)
        rooms.update(_rooms(tmp_path / f"d{i}"))
    stories = journey.Home(m, journey.load_campaign_plans(m)).stories
    return Game({**rooms, HUB_ID: home.arrival_body(stories)}), stories


def test_the_rooms_of_a_built_story_start_it_and_keep_the_place(tmp_path, monkeypatch):
    g, (aerie, village) = _story_game(tmp_path, monkeypatch)
    g.enter(HUB_ID, 0).run(home.begin_body(aerie))
    assert (g.at, g.party, g["Global.UInt16[0]"]) == (6000, [FREYA, STEINER], 300)
    assert g.flags(11000) == [1] and g["Global.UInt16[1200]"] == 5
    g[f"Global.Bit[{8712 + 70}]"] = 1                                    # a flag of the campaign's window
    g.enter(6002, 7).enter(HUB_ID, 0).run(home.begin_body(village))
    assert (g.at, g.party, g["Global.UInt16[0]"]) == (6100, [ZIDANE], 0)
    g.enter(HUB_ID, 0).run(home.continue_body(aerie))
    assert (g.at, g["Global.Int16[2]"], g.party, g["Global.UInt16[0]"]) == (6002, 7, [FREYA, STEINER], 300)
    assert g.flags(8712 + 70) == [1]
    g.enter(HUB_ID, 0).run(home.begin_body(aerie))                       # over again: what it had done is gone
    assert g.flags(8712 + 70, 11000) == [0, 1] and g["Global.UInt16[1200]"] == 5


def test_a_campaign_with_a_card_that_no_hub_lists(tmp_path, monkeypatch):
    """New Game straight into it: the card applies once, and nothing is recorded."""
    _stub(monkeypatch)
    campaign.build_campaign(_aerie(tmp_path) / "campaign.toml", out=tmp_path / "d")
    rooms = _rooms(tmp_path / "d")
    assert rooms[6001] == b"\x04"                                       # only the first room has anything to do
    g = Game(rooms).enter(6000, 0)
    assert (g.party, g["Global.UInt16[0]"], g.flags(11000)) == ([FREYA, STEINER], 300, [1])
    g.places, g["Global.UInt16[0]"] = [VIVI, None, None, None], 350
    g.enter(6000, 1)
    assert (g.party, g["Global.UInt16[0]"]) == ([VIVI], 350) and not any(g.save[home.HOME.base:home.CURRENT_BYTE + 1])


def test_new_game_into_a_storys_first_room_with_the_hub_beside_it(tmp_path, monkeypatch):
    g, (aerie, _village) = _story_game(tmp_path, monkeypatch, adopt=True)
    g.enter(6000, 0)
    assert g[f"Global.Bit[{home.AWAY_FLAG}]"] == 1 and g.party == [FREYA, STEINER]
    g.enter(6001, 3).enter(HUB_ID, 0)
    assert g.party == [ZIDANE]
    assert g.run(home.continue_body(aerie)).at == 6001


@pytest.mark.parametrize("newgame, rows, adopts", [("entry", 1, [True]), ("hub", 1, [False]), ("entry", 2, [False, False])])
def test_only_new_game_into_the_first_room_counts_the_story_as_picked(tmp_path, newgame, rows, adopts):
    _aerie(tmp_path)
    _village(tmp_path)
    m = journey.load_journeys(_write(tmp_path, "\n\n".join(ROWS.split("\n\n")[:rows])))
    plan = journey.build_deploy_plan(m, newgame=newgame)
    assert [s.adopt for s in plan.campaign_steps] == adopts and all(s.start is None for s in plan.campaign_steps)


def test_a_room_built_by_itself_is_the_room_of_the_campaign(tmp_path, monkeypatch):
    """The Build tab, `ff9mapkit build` and the test slot take one room file: it must know its story too."""
    _stub(monkeypatch)
    cdir = _aerie(tmp_path)
    _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    campaign.build_campaign(cdir / "campaign.toml", out=tmp_path / "whole")
    whole = _rooms(tmp_path / "whole")
    for i, name in enumerate(("LIFT", "YARD")):
        project = build.FieldProject.load(cdir / name / f"{name}.field.toml",
                                          flag_names={"lift_down": 11000})
        build.build_mod([project], tmp_path / name, mod_name="FF9CustomMap")
        assert _rooms(tmp_path / name)[6000 + i] == whole[6000 + i] != b"\x04"
    project.raw["field"]["id"] = 30999                                   # a test slot is not a place to come back to
    build.build_mod([project], tmp_path / "slot", mod_name="FF9CustomMap")
    assert _rooms(tmp_path / "slot")[30999] == b"\x04"


@pytest.mark.parametrize("around", ["", "bare", "entry"])
def test_a_room_of_no_story_is_built_as_before(tmp_path, monkeypatch, around):
    _stub(monkeypatch)
    cdir = _village(tmp_path)
    if around:
        _write(tmp_path, '[[journey]]\nid = "a"\n' + ('entry = 6100\n' if around == "bare" else
               'campaigns = ["village"]\nentry = { campaign = "village", field = "GATE" }\n'))
    campaign.build_campaign(cdir / "campaign.toml", out=tmp_path / "d")
    assert set(_rooms(tmp_path / "d").values()) == {b"\x04"}
    assert "story" not in stamp.read(tmp_path / "d")["members"][0]


# ---------------------------------------------------------------- what a second start puts back
def test_a_second_start_clears_what_the_first_one_left(tmp_path):
    """The campaign's own window, the numbers its rooms name, and the tables they keep; not a flag the file names for
    all, and not another story's."""
    chest = '\n[[chest]]\npos = [0, -300]\nitem = ["Potion", 1]\nflag = {}\n'
    table = ('\n[[npc]]\nname = "keeper"\nmodel = "GEO_NPC_F0_CSO"\npos = [0, -400]\n\n[behavior]\n[[behavior.table]]\n'
             'name = "visits"\nid = 6004880\nvalues = [3, 4]\npersist = true\n[[behavior.unit]]\nnpc = "keeper"\n'
             '[[behavior.unit.branch]]\ndo = { hold = [0, -400] }\n')
    _aerie(tmp_path, extra={"YARD": chest.format(11500) + chest.format('"for_all"') + table})
    _village(tmp_path)
    m = journey.load_journeys(_write(tmp_path, ROWS + '\n[[flag]]\nname = "for_all"\nindex = 12000\n'))
    h = journey.Home(m, journey.load_campaign_plans(m))
    clears = h.place("aerie", 6000).story.clears
    assert clears.spans == ((8712, 8712 + 3 * 64 - 1),) and clears.bits == (11000, 11500)
    assert clears.tables == (6004880,)
    assert h.place("aerie", 6001).story.clears is None                   # only the first room starts it
    room, e = behavior.persist_seed_block("visits", 6004880, [3, 4]), Engine()
    e.run(room)
    e.vec[6004880][:] = [9, 9]                                           # the player has been there
    assert e.run(room).vec[6004880] == [9, 9]
    assert e.run(behavior.persist_forget(6004880) + room).vec[6004880] == [3, 4]


def test_a_start_leaves_the_numbers_that_another_story_names(tmp_path):
    """A room may name a flag that lies among those the file gives another campaign: the Workspace numbers a chest from the
    campaign's own flag_base. Only this story's are put back; one that both use is reported, and counts as this one's."""
    chest = '\n[[chest]]\npos = [0, -300]\nitem = ["Potion", 1]\nflag = {}\n'
    _aerie(tmp_path, extra={"YARD": chest.format(8730)})
    well = _village(tmp_path) / "WELL" / "WELL.field.toml"
    well.write_text(well.read_text(encoding="utf-8") + chest.format(8720) + chest.format(8730), encoding="utf-8")
    m = journey.load_journeys(_write(tmp_path, ROWS + '\n[[flag]]\nname = "for_all"\nindex = 8740\n'))
    h = journey.Home(m, journey.load_campaign_plans(m))
    clears = h.place("aerie", 6000).story.clears
    assert h.windows["aerie"][:2] == (8712, 8903) and clears.keep == (8720, 8740)
    assert clears.all_bits() == [*(i for i in range(8712, 8904) if i not in (8720, 8740)), 11000]


def test_a_slice_of_the_game_starts_anew_and_says_so(tmp_path):
    cdir = _aerie(tmp_path, '\n[journey]\nscenario = 2600\n')
    p = _write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n')
    text = (cdir / "campaign.toml").read_text(encoding="utf-8")
    m = journey.load_journeys(p)
    assert journey.Home(m, journey.load_campaign_plans(m)).stories[0].resume is True
    (cdir / "campaign.toml").write_text(text.replace("[campaign]\n", "[campaign]\nverbatim = true\n", 1), encoding="utf-8")
    m = journey.load_journeys(p)
    h = journey.Home(m, journey.load_campaign_plans(m))
    assert h.stories[0].resume is False and h.place("aerie", 6000).story.clears.spans[0] == home.GAME_FLAGS
    assert h.stories[0].slice and not home.Story(1, "a", "A", 6000).slice
    assert "from the beginning at every pick" in journey.render_journey_plan(m)
    (cdir / "campaign.toml").write_text((cdir / "campaign.toml").read_text(encoding="utf-8").replace(
        "scenario = 2600", "scenario = 2600\nresume = true", 1), encoding="utf-8")
    assert [w for w in _lint(p, rooms=False, deep=False)[1] if "run on the game's own story flags" in w]


# ---------------------------------------------------------------- the first room's own start
def test_a_first_room_that_changes_the_party_after_the_card_is_reported(tmp_path):
    """Highgale's first room does it itself today: with a card it would do it again at every entry."""
    _aerie(tmp_path, extra={"LIFT": '\n[party]\nadd = ["vivi"]\n'})
    said = [w for w in _lint(_write(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n'))[1] if "first room LIFT" in w]
    assert len(said) == 1 and "when they come back to that room later" in said[0]


# ---------------------------------------------------------------- the whole deploy
@pytest.mark.parametrize("single", [None, ""])
def test_the_deploy_installs_a_hub_with_stories(tmp_path, monkeypatch, capsys, single):
    _aerie(tmp_path, extra={"HALL": DOOR.format(HUB_ID, 0)})
    _village(tmp_path)
    rc, got = _install(_write(tmp_path, ROWS), tmp_path, monkeypatch, single)
    assert rc == 0 and set().union(*got.values()) == {4500, 6000, 6001, 6002, 6100, 6101}
    assert "Traceback" not in capsys.readouterr().err


def test_a_story_that_changed_its_place_in_the_file_stops_a_deploy(tmp_path, monkeypatch):
    _stub(monkeypatch)
    _aerie(tmp_path)
    _village(tmp_path)
    toml = tmp_path / "village" / "campaign.toml"
    _write(tmp_path, ROWS)
    campaign.build_campaign(toml)
    _write(tmp_path, '[[journey]]\ncampaigns = ["village"]\n\n[[journey]]\ncampaigns = ["aerie"]\n')
    with pytest.raises(build.BuildError, match="story"):
        campaign.build_campaign(toml)
    assert campaign.build_campaign(toml, allow_reflow=True)

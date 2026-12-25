"""Rename, take out, put back and move the stories of a hub (rearrange.py).

A save finds the player's place in a story by the place of its [[journey]] row, and the flags of its rooms come after those
of the rows above it. So whatever is done to one story, no other story gets other numbers. The hubs are built and played as
in test_home_hub.py, on any checkout."""
from __future__ import annotations

import shutil
import tomllib

import pytest

from ff9mapkit import campaign, deploy, home, journey, rearrange, stamp
from ff9mapkit.campaign import CampaignError
from ff9mapkit.deploystack import dictionary_ids_at

from ._playthrough import stand_in
from .test_home_hub import AERIE, KEEPER, MENU, STAY, _own_hub, _play
from .test_journey_doors import BODY, DOOR, _install
from .test_journeystart import HUB, _campaign, _write
from .test_startcard import FREYA, HUB_ID, STEINER, ZIDANE, _aerie, _village

DALI = '[[journey]]\nid = "dali"\nname = "Dali"\nentry = 30840\nset_scenario = 2600\n'
#: three stories and a field that is installed already, with notes of the author's own around them
FOUR = ('# the cliff\n[[journey]]\ncampaigns = ["aerie"]   # mine\n\n' + DALI + '\n# down in the valley\n[[journey]]\nid = "low"\n'
        'campaigns = ["village", "mill"]\n[journey.seed]\ninventory = [["Potion", 5]]\n\n[[journey]]\ncampaigns = ["cave"]\n\n'
        '# shared by them all\n[[flag]]\nname = "bell"\nindex = 12000\n')


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _made(root):
    """The campaigns of :data:`FOUR`."""
    _aerie(root)
    _village(root)
    for folder, base in (("mill", 6200), ("cave", 6300)):
        _campaign(root, folder, base, [folder.upper()], extra={folder.upper(): BODY})


@pytest.fixture
def four(tmp_path):
    _made(tmp_path)
    return _write(tmp_path, FOUR)


def _numbers(path) -> dict:
    """What a save knows of each story: where its record lies, and the flags of its campaigns."""
    m = journey.load_journeys(path)
    h = journey.home_of(m)
    return {s.id: (s.record, {f: h.windows[f] for f in next(j for j in m.journeys if j.id == s.id).campaigns})
            for s in h.stories}


def _ids(path, what="journeys"):
    return [j.id for j in getattr(journey.load_journeys(path), what)]


def _errors(path):
    return journey.lint_manifest(journey.load_journeys(path))[0]


def _without(numbers, *ids):
    return {i: n for i, n in numbers.items() if i not in ids}


# ---------------------------------------------------------------- take out, put back
@pytest.mark.parametrize("jid", ["aerie", "dali", "low", "cave"])
def test_a_story_that_is_taken_out_moves_no_other_story(four, jid):
    raw, before = four.read_bytes(), _numbers(four)
    rearrange.take_out_story(four, jid).apply()
    assert _ids(four) == [i for i in ("aerie", "dali", "low", "cave") if i != jid] and _ids(four, "removed") == [jid]
    assert _ids(four, "rows") == ["aerie", "dali", "low", "cave"]
    assert _numbers(four) == _without(before, jid) and _errors(four) == []
    now, was = four.read_text(encoding="utf-8").splitlines(), raw.decode().splitlines()
    added = [ln for ln in now if ln not in was]
    assert len(added) == 1 and added[0].startswith("removed = ") and added[0].endswith(journey.REMOVED_SAYS)
    assert [ln for ln in now if ln not in added] == was
    assert len(journey.manifest_to_hub_spec(journey.load_journeys(four)).journeys) == 3

    rearrange.put_back_story(four, jid).apply()
    assert four.read_bytes() == raw and _numbers(four) == before


def test_what_becomes_of_its_campaigns_changes_nothing_for_the_others(four):
    before = _numbers(four)
    rearrange.take_out_story(four, "low").apply()
    row = tomllib.loads(four.read_text(encoding="utf-8"))["journey"][2]
    assert row["removed"] == [{"rooms": 2, "flags_per_field": 64, "flag_base": 8712}, {"rooms": 1, "flags_per_field": 64, "flag_base": 8712}]
    _campaign(four.parent, "village", 6100, ["GATE", "WELLS", "INN", "SHED"])                # it goes on as a mod of its own
    assert _numbers(four) == _without(before, "low")
    shutil.rmtree(four.parent / "village")
    shutil.rmtree(four.parent / "mill")                                                      # ... or its author throws it away
    assert _numbers(four) == _without(before, "low") and _errors(four) == []
    with pytest.raises(CampaignError, match="there is no campaign in village/ any more"):
        rearrange.put_back_story(four, "low")


def test_a_row_that_is_cut_out_by_hand_does_move_them(four):
    """What the tests above would look like if a story lost its row."""
    before, text = _numbers(four), four.read_text(encoding="utf-8")
    four.write_text(text[:text.index("# the cliff")] + text[text.index("[[journey]]\nid = \"dali\""):], encoding="utf-8")
    now = _numbers(four)
    assert now.keys() == {"low", "cave"} and all(now[i] != before[i] for i in now)


def test_the_save_goes_on(tmp_path):
    """One save, played through three installs of the hub: all stories, one of them taken out, and put back."""
    _aerie(tmp_path)
    _village(tmp_path)
    p = _own_hub(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n\n[[journey]]\ncampaigns = ["village"]\n')
    g = _play(p).talk(AERIE, "Begin")
    g.enter(6002, 7).enter(HUB_ID, 0).talk("village").enter(6101, 3).enter(HUB_ID, 0)

    def installed_again():
        for old in tmp_path.glob("dist*"):
            shutil.rmtree(old)
        new = _play(p)
        new.save, new.places = g.save, g.places
        return new.enter(HUB_ID, 0)
    rearrange.take_out_story(p, "aerie").apply()
    g = installed_again()
    assert 6000 not in g.rooms
    g.talk("village", "Continue")
    assert g.shown[0] == ("Kupo! Which journey will you take?", ["village", STAY])
    assert (g.at, g["Global.Int16[2]"], g.party) == (6101, 3, [ZIDANE])
    g.enter(HUB_ID, 0)

    rearrange.put_back_story(p, "aerie").apply()
    g = installed_again().talk(AERIE, "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party, g["Global.UInt16[0]"]) == (6002, 7, [FREYA, STEINER], 300)


def test_what_still_speaks_of_the_story_is_said(tmp_path):
    """A menu that names it can't be built without it, and a door into it leads nowhere."""
    _aerie(tmp_path)
    _village(tmp_path)
    moogle = '\n[[npc]]\nname = "mog"\nmodel = 220\npos = [0, -400]\n\n[[choice]]\nnpc = "mog"\nprompt = "Kupo?"\n' \
             'options = [{ journey = "aerie" }, { text = "Stay" }]\n'
    _campaign(tmp_path, "cave", 6300, ["CAVE"], extra={"CAVE": BODY + DOOR.format(6001, 0) + DOOR.format(6000, 0)})
    rows = "".join(f'[[journey]]\ncampaigns = ["{c}"]\n\n' for c in ("aerie", "village", "cave"))
    p = _own_hub(tmp_path, rows, KEEPER.format("keeper", 0) + MENU + 'journeys = ["aerie", "village"]\n' + moogle)
    said = rearrange.take_out_story(p, "aerie").says
    assert said[0].startswith("the hub's room names it in a menu. Take it out there too") and len(said) == 4
    assert said[1].startswith("cave/CAVE's door still leads into it")
    assert "Its rooms stay in aerie/" in said[2] and "You can put it back" in said[2] and "A save made inside it" in said[3]
    rearrange.take_out_story(p, "aerie").apply()
    assert any("'aerie' was taken out of the journeys.toml" in e for e in _errors_with_rooms(p))
    assert len(rearrange.take_out_story(p, "village").says) == 3                         # the same menu names it; no door


def test_what_waits_for_its_end_is_said(tmp_path):
    _aerie(tmp_path)
    _campaign(tmp_path, "cave", 6300, ["CAVE"], extra={"CAVE": BODY + DOOR.format(6300, 0) + 'requires_flag = "Aerie.finished"\n'})
    p = _own_hub(tmp_path, '[[journey]]\ncampaigns = ["aerie"]\n\n[[journey]]\ncampaigns = ["cave"]\n')
    said = rearrange.take_out_story(p, "aerie").says
    assert said[0].startswith("cave/CAVE waits for the end of it (aerie.finished). Take that out there too: that room")
    assert not any("waits for" in s for s in rearrange.take_out_story(p, "cave").says)
    rearrange.take_out_story(p, "aerie").apply()
    assert any("the hub has no story 'Aerie'" in e for e in _errors_with_rooms(p))


def _errors_with_rooms(path):
    return journey.lint_manifest(journey.load_journeys(path), rooms=True)[0]


def test_a_campaign_that_is_gone_already(four):
    """Its author threw the folder away first: nothing here knows any more what the stories below were counted from."""
    shutil.rmtree(four.parent / "village")
    change = rearrange.take_out_story(four, "low")
    assert change.says[0].startswith("There is no campaign in village/. If the game has this story, put that folder back first")
    change.apply()
    assert tomllib.loads(four.read_text(encoding="utf-8"))["journey"][2]["removed"][0] == {"rooms": 0}
    assert _errors(four) == []
    rearrange.put_back_story(four, "low").apply()                                            # as it was: an arc not forked yet


def test_a_campaign_that_can_not_be_read_has_to_be_put_right_first(four):
    toml = four.parent / "village" / "campaign.toml"
    toml.write_text(toml.read_text(encoding="utf-8") + "\n[[field]\n", encoding="utf-8")
    with pytest.raises(CampaignError, match="village/campaign.toml can't be read, and the row has to say which story flags it has"):
        rearrange.take_out_story(four, "low")
    rearrange.take_out_story(four, "cave").apply()                                           # the others can go


def test_a_row_that_is_taken_out_by_hand(four):
    """`removed = true` is enough while its campaigns are there: their own files say what they have."""
    before, text = _numbers(four), four.read_text(encoding="utf-8")
    four.write_text(text.replace('campaigns = ["aerie"]', 'removed = true\ncampaigns = ["aerie"]'), encoding="utf-8")
    assert _numbers(four) == _without(before, "aerie") and _errors(four) == []
    toml = four.parent / "aerie" / "campaign.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace('party = ["freya", "steiner"]', "party = 5"), encoding="utf-8")
    assert _numbers(four) == _without(before, "aerie")                                       # nobody reads its card
    shutil.rmtree(four.parent / "aerie")
    with pytest.raises(journey.JourneyError, match=r"'aerie' was taken out, and aerie/campaign.toml can't be read any more.*rooms = 14"):
        journey.load_campaign_plans(journey.load_journeys(four))
    text = four.read_text(encoding="utf-8")
    four.write_text(text.replace("removed = true", "removed = [{ rooms = 3, flags_per_field = 64, flag_base = 8712 }]"), encoding="utf-8")
    assert _numbers(four) == _without(before, "aerie") and _errors(four) == []


@pytest.mark.parametrize("said", ['"yes"', "[{ rooms = 3 }, { rooms = 1 }]", "[{ flag_base = 9000 }]", '[{ rooms = "a" }]', "[3]", "7"])
def test_a_removed_that_says_something_else_is_refused(four, said):
    text = four.read_text(encoding="utf-8")
    four.write_text(text.replace('campaigns = ["aerie"]', f'removed = {said}\ncampaigns = ["aerie"]'), encoding="utf-8")
    with pytest.raises(journey.JourneyError, match="'aerie': removed must be true, or say for each campaign"):
        journey.load_journeys(four)


def test_adding_its_campaign_again(four):
    """...is refused with the way back, and an id of a row that is out is not given to another."""
    rearrange.take_out_story(four, "aerie").apply()
    with pytest.raises(journey.JourneyError, match="'aerie' is in the story 'Highgale Heights' already, which was taken out"):
        journey.story_row(journey.load_journeys(four), ["aerie"])
    (four.parent / "more").mkdir()
    _campaign(four.parent / "more", "aerie", 6400, ["ELSE"])
    assert 'id = "aerie_2"' in journey.story_row(journey.load_journeys(four), ["more/aerie"])
    with open(four, "a", encoding="utf-8") as f:                                              # by hand, as two rows of one story
        f.write('\n[[journey]]\nid = "again"\ncampaigns = ["aerie"]\n')
    with pytest.raises(CampaignError, match="By now aerie is in the story Highgale Heights"):
        rearrange.put_back_story(four, "aerie")


def test_what_is_not_there_or_done_already(four):
    for change, says in ((lambda: rearrange.take_out_story(four, "nope"), "no journey 'nope'"),
                         (lambda: rearrange.put_back_story(four, "low"), "is in the hub already"),
                         (lambda: rearrange.rename_story(four, "low", "village"), "The story is called village already"),
                         (lambda: rearrange.rename_story(four, "low", "  "), "needs a name")):
        with pytest.raises(CampaignError, match=says):
            change()
    rearrange.take_out_story(four, "low").apply()
    with pytest.raises(CampaignError, match="is out of the hub already"):
        rearrange.take_out_story(four, "low")


def test_a_layout_that_can_not_be_edited_is_left_alone(tmp_path):
    p = tmp_path / "journeys.toml"
    p.write_text('journey = [{ id = "a", entry = 4100 }, { id = "b", entry = 4200 }]\n[hub]\nid = 4500\n', encoding="utf-8")
    before = p.read_bytes()
    with pytest.raises(CampaignError, match="can't be edited safely"):
        rearrange.take_out_story(p, "a")
    assert p.read_bytes() == before


# ---------------------------------------------------------------- the order of the menu
@pytest.mark.parametrize("own_room", [False, True])
def test_the_order_is_a_list_of_its_own(tmp_path, own_room):
    _made(tmp_path)
    p = _own_hub(tmp_path, FOUR) if own_room else _write(tmp_path, FOUR)
    raw, before = p.read_bytes(), _numbers(p)
    rearrange.order_stories(p, ["cave", "dali", "aerie", "low"]).apply()
    assert _ids(p) == ["cave", "dali", "aerie", "low"] and _ids(p, "rows") == ["aerie", "dali", "low", "cave"]
    assert _numbers(p) == before and _errors(p) == []
    g = _play(p).talk("cave")
    assert g.shown[0][1] == ["cave", "Dali", AERIE, "village", STAY] and g.at == 6300
    rearrange.take_out_story(p, "dali").apply()
    assert _ids(p) == ["cave", "aerie", "low"]
    rearrange.put_back_story(p, "dali").apply()
    assert _ids(p) == ["cave", "dali", "aerie", "low"]                                       # where it was in the list too
    rearrange.order_stories(p, ["aerie", "dali", "low", "cave"]).apply()                     # the file's own order needs no list
    assert p.read_bytes() == raw and rearrange.order_stories(p, ["aerie", "dali", "low", "cave"]).edits == []


def test_a_row_that_is_added_later_comes_last(four):
    rearrange.order_stories(four, ["low", "cave", "aerie", "dali"]).apply()
    with open(four, "a", encoding="utf-8") as f:
        f.write('\n[[journey]]\nid = "new"\nentry = 30850\n')
    assert _ids(four) == ["low", "cave", "aerie", "dali", "new"]


@pytest.mark.parametrize("ids", [["aerie"], ["aerie", "dali", "low", "low"], ["aerie", "dali", "low", "cave", "x"]])
def test_an_order_names_every_story_once(four, ids):
    with pytest.raises(CampaignError, match="every journey of the hub, and each of them once"):
        rearrange.order_stories(four, ids)


def test_an_order_that_is_none(four):
    text = four.read_text(encoding="utf-8")
    four.write_text(text.replace('name = "H"', 'name = "H"\norder = ["low", "gone"]'), encoding="utf-8")
    m = journey.load_journeys(four)
    assert [j.id for j in m.journeys] == ["low", "aerie", "dali", "cave"]
    assert any("[hub] order names 'gone', which no [[journey]] row is called" in w for w in journey.lint_manifest(m)[1])
    four.write_text(text.replace('name = "H"', 'name = "H"\norder = "low"'), encoding="utf-8")
    with pytest.raises(journey.JourneyError, match="must be a list of journey ids"):
        journey.load_journeys(four)
    four.write_text(text.replace(HUB, ""), encoding="utf-8")
    with pytest.raises(CampaignError, match="has no \\[hub\\]"):
        rearrange.order_stories(four, ["low", "aerie", "dali", "cave"])


def test_a_menu_that_names_its_journeys_keeps_its_own_order(tmp_path):
    _made(tmp_path)
    p = _own_hub(tmp_path, FOUR, KEEPER.format("keeper", 0) + MENU + 'journeys = ["aerie", "low"]\n')
    change = rearrange.order_stories(p, ["low", "aerie", "dali", "cave"])
    assert change.says == ["The menu in the hub's room names its journeys one by one, and keeps the order it has there."]
    change.apply()
    assert any("[hub] order: the hub's room" in w for w in journey.lint_manifest(journey.load_journeys(p))[1])


# ---------------------------------------------------------------- another name
def test_a_new_name_is_a_new_line_in_the_menu(four):
    before = _numbers(four)
    for jid, new, files in (("aerie", "The Cliff", ["campaign.toml"]), ("low", "Low Town", ["campaign.toml"]),
                            ("dali", "Dali, at last", ["journeys.toml"])):
        change = rearrange.rename_story(four, jid, f"  {new} ")
        assert [p.name for p, _a, _b in change.edits] == files and jid in change.says[0]
        change.apply()
    m = journey.load_journeys(four)
    assert [(j.id, j.name) for j in m.journeys] == [("aerie", "The Cliff"), ("dali", "Dali, at last"), ("low", "Low Town"), ("cave", "cave")]
    assert _numbers(four) == before and _errors(four) == []
    card = campaign.load_campaign(four.parent / "aerie" / "campaign.toml").journey
    assert card["name"] == "The Cliff" and card["party"] == ["freya", "steiner"]
    assert campaign.load_campaign(four.parent / "village" / "campaign.toml").journey == {"name": "Low Town"}
    assert _play(four).talk("Low Town").at == 6100


def test_a_story_whose_campaign_is_not_made_yet_has_no_card_to_name(four):
    shutil.rmtree(four.parent / "cave")
    with pytest.raises(CampaignError, match="on the card in cave/campaign.toml, and there is no campaign yet"):
        rearrange.rename_story(four, "cave", "The Cave")


def test_a_room_that_gets_another_name_is_renamed_in_a_row_that_is_out_too(four):
    text = four.read_text(encoding="utf-8")
    four.write_text(text.replace('campaigns = ["cave"]\n', 'id = "c"\ncampaigns = ["cave"]\nentry = { campaign = "cave", field = "CAVE" }\n'),
                    encoding="utf-8")
    rearrange.take_out_story(four, "c").apply()
    rearrange.rename_room(four.parent / "cave" / "campaign.toml", "CAVE", "HOLE").apply()
    rearrange.put_back_story(four, "c").apply()
    assert journey.load_journeys(four).journeys[-1].entry.field == "HOLE" and _errors(four) == []


# ---------------------------------------------------------------- the deploy
@pytest.mark.parametrize("single", [None, ""])
def test_the_next_deploy_goes_through_without_asking(four, tmp_path, monkeypatch, capsys, single):
    """A row that was cut out moved the numbers of every story below it, and the deploy stopped for that."""
    text = four.read_text(encoding="utf-8")
    four.write_text(text.replace('id = "dali"\nname = "Dali"\nentry = 30840', 'id = "dali"\nname = "Dali"\nentry = 30840\nremoved = true'),
                    encoding="utf-8")                                                         # field 30840 is in no install here
    rc, was = _install(four, tmp_path, monkeypatch, single)
    game = tmp_path / "game"
    assert rc == 0 and set().union(*was.values()) == {HUB_ID, 6000, 6001, 6002, 6100, 6101, 6200, 6300}

    def members():
        return {m["id"]: m for f in was for m in stamp.members(game / f)}
    before = members()
    rearrange.take_out_story(four, "aerie").apply()
    capsys.readouterr()
    report = deploy.deploy_journey(four, game=game, apply=True, single_folder=single, backups_dir=tmp_path / "b2",
                                   reverts_dir=tmp_path / "r", verbose=True)
    said = capsys.readouterr()
    assert report["rc"] == 0, said.err
    left = {i: m for i, m in members().items() if i in (6100, 6101, 6200, 6300)}
    assert left == {i: before[i] for i in left} and len(left) == 4
    now = {f: set(dictionary_ids_at(game / f)) for f in was}
    if single is None:                                                                        # its own folder is not touched
        assert now["FF9CustomMap-aerie"] == {6000, 6001, 6002}
        assert "Untick FF9CustomMap-aerie in the launcher (MODS > Installed Mods). It has Highgale Heights, which was taken" in said.out
    else:
        assert set().union(*now.values()) == {HUB_ID, 6100, 6101, 6200, 6300} and "Untick" not in said.out
    assert "DROPS DictionaryPatch" not in said.out + said.err                                 # they were taken out on purpose


def test_what_a_deploy_leaves_out(four):
    assert deploy._journey_signature(journey.load_journeys(four)) == "aerie,cave,dali,low"
    rearrange.take_out_story(four, "aerie").apply()
    rearrange.take_out_room(four.parent / "village" / "campaign.toml", "WELL").apply()
    m = journey.load_journeys(four)
    assert sorted(journey.taken_out(m)) == [(6000, "LIFT"), (6001, "YARD"), (6002, "HALL"), (6101, "WELL")]
    assert deploy._journey_signature(m) == "aerie,cave,dali,low"                              # the folder is still this hub's
    assert "TAKEN OUT (their rows stay in journeys.toml): aerie" in journey.render_journey_plan(m)
    assert home.floor(4) == journey._ceiling(m.rows)

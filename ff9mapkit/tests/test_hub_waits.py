"""What can wait for a story of the hub to be finished, and what the check of the hub says about things that would never
come: a story on no menu, a row behind a flag that nothing sets, a door to a room that nobody installs, a party that is
walked by somebody who is not in it."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from ff9mapkit import build, campaign, flags, home, journey, savenumbers

from ._playthrough import Built, stand_in
from .test_home_hub import AERIE, KEEPER, MENU, VILLAGE, _load, _own_hub, _play, _room
from .test_journey_doors import BODY, DOOR
from .test_journeystart import _campaign, _write
from .test_startcard import HUB_ID, ROWS, _aerie, _lint, _village

ONE = ROWS.split("\n\n")[0] + "\n"
END = home.END_ENTRANCE
DONE = "aerie.finished"
MODEL = 'model = "GEO_MAIN_F0_FRJ"\n'
ASKS = '\n[[choice]]\nnpc = "keeper"\nprompt = "Which?"\noptions = [{{ journey = "aerie" }}, {}{{ text = "Stay" }}]\n'
SHARED = '\n[[flag]]\nname = "fair_open"\nindex = 14000\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _hub(root, more, rows=ROWS):
    """Two stories and a hub that is a room of its own, with ``more`` in it beside its keeper."""
    if not (root / "aerie").is_dir():
        _aerie(root)
        _village(root)
    return _own_hub(root, rows, KEEPER.format("keeper", 0) + more)


def _said(path, word, **kw) -> list:
    errors, warnings = _lint(path, **kw)
    assert errors == []
    return [w for w in warnings if word in w]


# ---------------------------------------------------------------- "<story>.finished" as a condition
def test_a_story_opens_when_another_is_finished(tmp_path):
    g = _play(_hub(tmp_path, ASKS.format('{ journey = "village", requires_flag = "aerie.finished" }, ')))
    g.talk("Stay")
    assert g.shown[-1][1] == [AERIE, "Stay"]
    g.talk(AERIE, "Begin").enter(HUB_ID, 0).talk("Stay")                 # come home, but not by its end
    assert g.shown[-1][1] == [AERIE, "Stay"]
    g.talk(AERIE, "Continue").enter(HUB_ID, END).talk("Stay")
    assert g.shown[-1][1] == [f"{AERIE} (finished)", VILLAGE, "Stay"]
    g.talk(VILLAGE).enter(HUB_ID, END).talk("Stay")
    assert g.shown[-1][1] == [f"{AERIE} (finished)", f"{VILLAGE} (finished)", "Stay"]
    g.talk(f"{AERIE} (finished)", "Start over", "Yes, start over").enter(HUB_ID, 0).talk(f"{VILLAGE} (finished)", "Continue")
    assert g.at == 6100                                                  # it has been finished, whatever comes after


def test_a_door_and_a_person_of_the_hub_wait_for_it(tmp_path):
    waits = f'requires_flag = "{DONE}"\n'
    p = _hub(tmp_path, MENU + DOOR.format(6100, 0) + waits + KEEPER.format("fan", 300) + waits)
    g = _play(p)
    assert g.walk_out().at == HUB_ID
    assert g.talk(AERIE, "Begin").enter(HUB_ID, END).walk_out().at == 6100
    fan = next(n for n in _load(p.parent / "HOME" / "HOME.field.toml").raw["npc"] if n["name"] == "fan")
    assert fan["requires_flag"] == home.Record(1).done and g.flags(home.Record(1).done, home.Record(2).done) == [1, 0]


def test_a_room_of_another_story_waits_for_it(tmp_path):
    """The hub has said it before the player can get there."""
    _aerie(tmp_path)
    cdir = _village(tmp_path)
    gate = cdir / "GATE" / "GATE.field.toml"
    gate.write_text(gate.read_text(encoding="utf-8") + DOOR.format(6101, 0) + f'requires_flag = "{DONE}"\n', encoding="utf-8")
    p = _write(tmp_path, ROWS)
    assert _said(p, "permanently locked", rooms=True) == [] == _said(p, "flag", rooms=True)
    g = _play(p).talk(VILLAGE)
    assert g.walk_out().at == 6100
    g.enter(HUB_ID, 0).talk(AERIE, "Begin").enter(HUB_ID, END).talk(VILLAGE, "Continue")
    assert g.walk_out().at == 6101
    alone = _load(gate)                                                  # and the room by itself is the same one
    assert alone.raw["gateway"][0]["requires_flag"] == home.Record(1).done and build.lint_logic(alone) == []


@pytest.mark.parametrize("listed", [True, False])
def test_a_town_that_is_in_no_story_waits_for_it(tmp_path, listed):
    """A campaign whose moogle offers the stories, in a row of its own or in none."""
    _aerie(tmp_path)
    town = _campaign(tmp_path, "town", 6200, ["SQUARE"],
                     extra={"SQUARE": BODY + KEEPER.format("mog", 400) + ASKS.replace("keeper", "mog").format(
                         f'{{ text = "The feast", requires_flag = "{DONE}" }}, ')})
    own = town / "campaign.toml"                                         # (flags of its own: one save holds it and the stories)
    own.write_text(re.sub(r"flag_base *= *\d+", "flag_base = 13000", own.read_text(encoding="utf-8")), encoding="utf-8")
    row = '\n[[journey]]\nid = "town"\ncampaigns = ["town"]\nentry = { campaign = "town", field = "SQUARE" }\n'
    p = _write(tmp_path, ONE + row * listed)
    errors, warnings = campaign.lint_campaign(campaign.load_campaign(town / "campaign.toml"), town,
                                              joined=journey.joined_beside(town), rooms=True)
    assert errors == [] == [w for w in warnings if DONE in w or "locked" in w]
    campaign.build_campaign(town / "campaign.toml", out=tmp_path / "town_dist")
    g = _play(p).install(tmp_path / "town_dist").enter(6200, 0).talk("Stay")
    assert g.shown[-1][1] == [AERIE, "Stay"]
    g.talk(AERIE, "Begin").enter(6200, END).talk("The feast")
    assert build.lint_logic(_load(town / "SQUARE" / "SQUARE.field.toml")) == []


def test_a_single_room_beside_the_hub_waits_for_it(tmp_path):
    _aerie(tmp_path)
    _write(tmp_path, ONE)
    room = _room(tmp_path, KEEPER.format("fan", 400) + f'requires_flag = "{DONE}"\n', fid=4600, name="PIER", folder="PIER")
    assert _load(room).raw["npc"][0]["requires_flag"] == home.Record(1).done and build.lint_logic(_load(room)) == []


def test_another_hubs_story_of_that_number_does_not_count(tmp_path):
    """Two hubs in one save: the record says finished, and is not about this one's story."""
    p = _hub(tmp_path, ASKS.format('{ journey = "village", requires_flag = "aerie.finished" }, '))
    g, rec = _play(p), home.Record(1)
    g[f"Global.Bit[{rec.finished}]"], g[f"Global.Byte[{rec.whose}]"] = 1, home.mark_of("somebody_elses")
    g[f"Global.Bit[{rec.done}]"] = 1                                     # what their hub made of it
    g.enter(HUB_ID, 0).talk("Stay")
    assert g.shown[-1][1] == [AERIE, "Stay"] and g.flags(rec.finished, rec.done) == [1, 0]
    g[f"Global.Byte[{rec.whose}]"] = 0                                   # a record from before there were marks is its own
    assert g.enter(HUB_ID, 0).flags(rec.done) == [1]


def test_the_number_goes_with_the_story_not_with_its_place(tmp_path):
    p = _hub(tmp_path, MENU, ROWS.replace('["aerie"]', '["aerie"]\nsave = 5').replace('["village"]', '["village"]\nsave = 2'))
    p.write_text("format = 2\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
    names = journey.story_flag_names(journey.load_journeys(p))
    assert names == {"aerie.finished": home.Record(5).done, "village.finished": home.Record(2).done}


@pytest.mark.parametrize("where", [
    '\n[[on_entry]]\nset_flags = [{{ flag = "{0}", value = 1 }}]\n',
    '\n[[chest]]\npos = [0, -300]\nitem = "Potion"\nflag = "{0}"\n',
    '\n[cutscene]\nsteps = [{{ say = "x" }}, {{ set_flag = ["{0}", 1] }}]\n',
    '\n[startup]\nflags = [{{ flag = "{0}", value = 1 }}]\n',
])
def test_nobody_sets_it_but_the_hub(tmp_path, where):
    errors = _lint(_hub(tmp_path, MENU + where.format(DONE)))[0]
    assert len(errors) == 1 and "can only be waited for" in errors[0] and 'then_warp = "end"' in errors[0]


def test_a_card_cant_set_it_either(tmp_path):
    _aerie(tmp_path, card='[journey]\nflags = [{ flag = "aerie.finished" }]\n')
    assert any("can only be waited for" in e for e in _lint(_write(tmp_path, ONE))[0])


@pytest.mark.parametrize("beside, says", [(True, "the hub has no story 'lamp'. It has 'aerie'."), (False, "there is no journeys.toml")])
def test_a_story_that_is_not_there(tmp_path, beside, says):
    cdir = _aerie(tmp_path, extra={"LIFT": DOOR.format(6001, 0) + 'requires_flag = "lamp.finished"\n'})
    if beside:
        _write(tmp_path, ONE)
    errors, _w = campaign.lint_campaign(campaign.load_campaign(cdir / "campaign.toml"), cdir, joined=journey.joined_beside(cdir))
    assert len(errors) == 1 and "unknown flag name 'lamp.finished'" in errors[0] and says in errors[0]


def test_a_flag_of_the_authors_with_such_a_name_stays_theirs(tmp_path):
    own = '\n[[flag]]\nname = "Aerie.Finished"\nindex = 14000\n'
    p = _hub(tmp_path, MENU + '\n[[on_entry]]\nset_flags = [{ flag = "aerie.finished", value = 1 }]\n', ROWS + own)
    assert _lint(p)[0] == [] and journey.home_of(journey.load_journeys(p)).hub_flags.keys() == {14000}


def test_a_room_that_waits_for_it_still_has_flags_of_its_own(tmp_path):
    """Whatever counts the story flags of a project reads such a room too: one that it can't read has none, it would say."""
    wait = DOOR.format(6001, 0) + f'requires_flag = "{DONE}"\n\n[[chest]]\npos = [0, -300]\nitem = "Potion"\nflag = 13000\n'
    _aerie(tmp_path)
    cdir = _campaign(tmp_path, "village", 6100, ["GATE"], extra={"GATE": BODY + wait.replace("6001", "6100")})
    p = _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 0) + MENU + wait.replace("13000", "13001"))
    man = journey.load_journeys(p)
    hub = journey.home_of(man)
    assert 13000 in hub.flag_uses["village"] and 13001 in hub.hub_flags and {13000, 13001} <= hub.sets
    assert 13000 in journey.flags_near(tmp_path / "aerie").taken
    assert 13000 in campaign._own_flags(campaign.load_campaign(cdir / "campaign.toml"), cdir, journey.flags_near(cdir).names)
    savenumbers.write(p).apply()
    after = journey.load_journeys(p)
    assert after.numbered and journey.story_flag_names(after) == journey.story_flag_names(man)


def test_no_record_moves_and_the_new_bit_was_free():
    rec = home.Record(3)
    assert (rec.under_way, rec.finished, rec.done, rec.whose) == (rec.base * 8, rec.base * 8 + 1, rec.base * 8 + 2, rec.base + 1)
    assert flags.STORY_FINISHED == ".finished"


# ---------------------------------------------------------------- what the check says
def test_a_story_on_no_menu(tmp_path):
    p = _hub(tmp_path, ASKS.format(""))
    said = _said(p, "offers no row")
    assert len(said) == 1 and "'village'" in said[0] and "'aerie'" not in said[0] and 'journey = "village"' in said[0]
    assert _said(_hub(tmp_path, ASKS.format('{ journey = "village" }, ')), "offers no row") == []
    assert _said(_hub(tmp_path, MENU), "offers no row") == []                                 # a menu without a list has them all
    assert "for story 'aerie'," in _said(_hub(tmp_path, MENU + 'journeys = ["village"]\n'), "offers no row")[0]
    both = MENU.replace("[journey_menu]", "[[journey_menu]]")
    second = KEEPER.format("other", 300) + both.replace("keeper", "other")
    assert _said(_hub(tmp_path, both + 'journeys = ["village"]\n' + second + 'journeys = ["aerie"]\n'), "offers no row") == []


@pytest.mark.parametrize("single", [True, False])
def test_a_story_that_another_room_offers(tmp_path, single):
    p = _hub(tmp_path, MENU + 'journeys = ["aerie"]\n')
    assert _said(p, "offers no row")
    offers = KEEPER.format("mog", 0) + '\n[journey_menu]\nnpc = "mog"\njourneys = ["village"]\n'
    if single:
        _room(tmp_path, offers, fid=4600, name="PIER", folder="PIER")
    else:
        _campaign(tmp_path, "town", 6200, ["SQUARE"], extra={"SQUARE": BODY + offers})
    assert _said(p, "offers no row") == []


def test_a_story_that_can_not_be_offered_is_not_missed(tmp_path):
    """Its campaign is not made yet, or it was taken out."""
    p = _hub(tmp_path, ASKS.format(""), ONE + '\n[[journey]]\ncampaigns = ["village"]\nremoved = [{ rooms = 2 }]\n')
    assert _said(p, "offers no row") == []
    p = _hub(tmp_path, ASKS.format(""), ONE + '\n[[journey]]\ncampaigns = ["later"]\n')
    assert not any("offers no row" in w for w in _lint(p)[1])
    plan = journey.load_journeys(p)
    raw = campaign.load_room(plan.hub_room)
    assert journey._not_offered(plan, journey.home_of(plan), raw) == []


def test_a_row_behind_a_flag_that_nothing_sets(tmp_path):
    asks = ASKS.format('{ journey = "village", requires_flag = "fair_open" }, ')
    p = _hub(tmp_path, asks, ROWS + SHARED)
    said = _said(p, "nothing sets it")
    assert len(said) == 1 and "the row of story 'village' waits for story flag 'fair_open' (14000)" in said[0]
    assert 'set_flag = ["fair_open", 1]' in said[0]
    hub = journey.hub_project(journey.generate_hub(p))
    alone = _load(p.parent / "HOME" / "HOME.field.toml")
    for room in (hub, alone):
        said = [n for n in build.lint_logic(room) if "14000" in n]
        assert len(said) == 1 and said[0].startswith("choice #0, the row of story 'village' requires flag 14000, but nothing")


@pytest.mark.parametrize("who", ["room", "card", "row", "beside", "single", "hub"])
def test_who_can_set_it(tmp_path, who):
    sets = '\n[[on_entry]]\nset_flags = [{ flag = 14000, value = 1 }]\n'
    _aerie(tmp_path, extra={"HALL": sets * (who == "room")})
    _village(tmp_path, card='[journey]\nflags = [{ flag = "fair_open" }]\n' * (who == "card"))
    row = '\n[[journey]]\nid = "x"\nentry = 6300\nset_flags = [{ flag = 14000, value = 1 }]\n' * (who == "row")
    if who == "beside":
        _campaign(tmp_path, "town", 6200, ["SQUARE"], extra={"SQUARE": BODY + sets})
    if who == "single":
        _room(tmp_path, sets, fid=4600, name="PIER", folder="PIER")
    asks = ASKS.format('{ journey = "village", requires_flag = "fair_open" }, ' + '{ journey = "x" }, ' * (who == "row"))
    p = _hub(tmp_path, asks + sets * (who == "hub"), ROWS + row + SHARED)
    assert _said(p, "nothing sets it") == []
    for room in (journey.hub_project(journey.generate_hub(p)), _load(p.parent / "HOME" / "HOME.field.toml")):
        assert [n for n in build.lint_logic(room) if "14000" in n] == []


def test_a_flag_that_is_cleared_or_waited_for_to_be_clear(tmp_path):
    """Clearing is no setting, and what is there until then needs nobody."""
    asks = ASKS.format('{ journey = "village", requires_flag_clear = "fair_open" }, ')
    assert _said(_hub(tmp_path, asks, ROWS + SHARED), "nothing sets it") == []
    guard = KEEPER.format("guard", 400) + "requires_flag = 14000\nrequires_set = false\n"
    assert _said(_hub(tmp_path, MENU + guard), "nothing sets it") == []                       # the older way to say it
    record = ASKS.format(f'{{ journey = "village", requires_flag = {home.Record(1).finished} }}, ')
    assert _said(_hub(tmp_path, record), "nothing sets it") == []                             # the hub does
    stock = ASKS.format('{ journey = "village", requires_flag = 2600 }, ')
    assert _said(_hub(tmp_path, stock), "nothing sets it") == []                              # the game's own: nobody here knows


def test_a_room_of_a_story_behind_a_shared_flag_that_nothing_sets(tmp_path):
    _aerie(tmp_path, extra={"LIFT": DOOR.format(6001, 0) + 'requires_flag = "fair_open"\n'})
    _village(tmp_path)
    p = _write(tmp_path, ROWS + SHARED)
    said = _said(p, "permanently locked")
    assert len(said) == 1 and "member LIFT" in said[0] and "(14000) of journeys.toml" in said[0]
    _village(tmp_path, card='[journey]\nflags = [{ flag = "fair_open" }]\n')
    assert _said(p, "permanently locked") == []


def test_a_way_out_that_the_hubs_campaign_declares(tmp_path):
    """``[[seam]]`` says that the author means it: the room comes into the game in another way."""
    root = tmp_path / "studies"
    shutil.copytree(Path(__file__).resolve().parents[2] / "studies" / "test-things", root)
    assert _said(root / "journeys.toml", "31070") == []
    f = root / "hall" / "campaign.toml"
    f.write_text(re.sub(r"\[\[seam\]\].*?31070\n", "", f.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
    assert any("31070" in e and "[[seam]]" in e for e in _lint(root / "journeys.toml")[0])


def test_a_door_to_a_room_that_no_deploy_installs(tmp_path, monkeypatch):
    p = _hub(tmp_path, MENU + DOOR.format(4501, 0) + DOOR.format(4501, 1))
    said = _said(p, "field 4501")
    assert len(said) == 1 and "a door leads to field 4501" in said[0] and "nothing in this project makes" in said[0]
    _room(tmp_path, "", fid=4501, name="CELLAR", folder="CELLAR")
    said = _said(p, "field 4501")
    assert len(said) == 1 and "a deploy of journeys.toml doesn't install" in said[0]
    from ff9mapkit import newgame
    monkeypatch.setattr(newgame, "folders_with_field", lambda game, fid, **k: ["FF9CustomMap"] if fid == 4501 else [])
    assert _said(p, "field 4501", game=tmp_path) == []                                        # it is in the game already


def test_doors_of_the_hub_that_lead_somewhere(tmp_path):
    rows = ROWS + '\n[[journey]]\nid = "x"\nentry = 4700\n'
    more = "".join(DOOR.format(to, 0) for to in (HUB_ID, 6000, 4700, 100))
    assert [w for w in _said(_hub(tmp_path, MENU + more, rows), "leads to field")] == []
    asks = ASKS.format('{ text = "Down", warp = 4501 }, { journey = "village" }, ')
    assert ["a menu leads to field 4501" in w for w in _said(_hub(tmp_path, asks), "leads to field")] == [True]


# ---------------------------------------------------------------- who one walks as
def _walked(root, *, extra=None, card=None, rows=ONE):
    _aerie(root, extra=extra, **({"card": card} if card is not None else {}))
    return _said(_write(root, rows), "walks as him")


def test_a_party_without_the_one_who_is_walked(tmp_path):
    said = _walked(tmp_path)
    assert len(said) == 1 and "in LIFT, YARD, HALL" in said[0] and 'model = "GEO_MAIN_F0_FRJ"` (Freya)' in said[0]
    cdir = tmp_path / "aerie"                                                                 # the campaign by itself says so too
    alone = campaign.lint_campaign(campaign.load_campaign(cdir / "campaign.toml"), cdir)[1]
    assert [w for w in alone if "walks as him in LIFT, YARD, HALL" in w and w.startswith("[journey] ")]
    for room in ("LIFT", "HALL"):
        f = cdir / room / f"{room}.field.toml"
        f.write_text(f.read_text(encoding="utf-8").replace("[player]\n", "[player]\n" + MODEL), encoding="utf-8")
    assert ["in YARD. A room" in w for w in _said(_write(tmp_path, ONE), "walks as him")] == [True]


@pytest.mark.parametrize("card", ["", "[journey]\n", '[journey]\nparty = ["vivi", "Zidane"]\n', "[journey]\nparty = [1, 0]\n"])
def test_a_party_with_him(tmp_path, card):
    assert _walked(tmp_path, card=card) == []


def test_the_first_room_can_change_the_party(tmp_path):
    both = '\n[party]\nadd = ["zidane"]\n'
    assert _walked(tmp_path, extra={"LIFT": both}) == []
    gone = '\n[party]\nremove = ["zidane"]\nadd = ["steiner"]\n'
    said = _walked(tmp_path, extra={"LIFT": gone}, card="")
    assert len(said) == 1 and "GEO_MAIN_F0_STN" in said[0]


@pytest.mark.parametrize("joins", ['\n[party]\nadd = ["zidane"]\n', '\n[[on_entry]]\nparty_add = ["Zidane"]\n'])
def test_somebody_lets_him_join_later(tmp_path, joins):
    """Which rooms come before that, nobody can tell. The first one does."""
    said = _walked(tmp_path, extra={"YARD": joins})
    assert len(said) == 1 and "in LIFT. A room" in said[0]


def test_a_character_of_your_own_has_a_model_that_only_you_know(tmp_path):
    ondine = '\n[[playable]]\nid = 13\nname = "Ondine"\nborrow = "vivi"\n'
    said = _walked(tmp_path, extra={"LIFT": ondine}, card='[journey]\nparty = ["Ondine"]\n')
    assert len(said) == 1 and "GEO_" not in said[0] and "a `model` into the [player] table" in said[0]


def test_a_built_story_that_waits_plays_without_its_neighbour(tmp_path):
    """The bit is only ever 0 where no hub is: the door stays shut, and nothing else happens."""
    _aerie(tmp_path, extra={"LIFT": DOOR.format(6001, 0) + 'requires_flag = "village.finished"\n'})
    _village(tmp_path)
    p = _write(tmp_path, ROWS)
    campaign.build_campaign(tmp_path / "aerie" / "campaign.toml", out=tmp_path / "d", joined=journey.joined(
        journey.load_journeys(p), "aerie"))
    assert Built(tmp_path / "d").enter(6000, 0).walk_out().at == 6000

"""A hub of several rooms: `[hub] campaign = "town"`. The town is a campaign like any other, but it is no story: whoever is in
one of its rooms is home. Built and played as a whole, like the hub that is one room (test_home_hub.py)."""
from __future__ import annotations

import re
import shutil
import tomllib

import pytest

from ff9mapkit import build, campaign, deploy, deployfield, home, journey, journeyconvert, newgame, rearrange, savenumbers, stamp
from ff9mapkit.cli import main

from ._playthrough import Built, stand_in
from .test_campaign_battles import _battle
from .test_home_hub import AERIE, KEEPER, MENU, VILLAGE, _load, _own_hub, _room
from .test_journey_doors import BODY, DOOR, _install
from .test_journeystart import _campaign
from .test_startcard import FREYA, ROWS, STEINER, ZIDANE, _aerie, _lint, _village

SQUARE, INN = 6200, 6201
END = home.END_ENTRANCE
EVENT = '\n[[event]]\nzone = [[0, -200], [150, -200], [150, -350], [0, -350]]\nmessage = "Hi"\n'


@pytest.fixture(autouse=True)
def standin(monkeypatch):
    stand_in(monkeypatch)


def _town(root, *, square="", inn="", base=13000, rows=ROWS, hub="", menu=MENU, stories=True, card=""):
    """A town of a square, where the keeper has the menu, and an inn, with a door between the two; ``square`` and ``inn`` =
    more of their files. ``base`` = the first story flag of its rooms."""
    if stories:
        _aerie(root)
        _village(root)
    cdir = _campaign(root, "town", SQUARE, ["SQUARE", "INN"], extra={
        "SQUARE": BODY + KEEPER.format("keeper", 0) + menu + DOOR.format(INN, 0) + square,
        "INN": BODY + DOOR.format(SQUARE, 1) + inn})
    toml = cdir / "campaign.toml"
    toml.write_text(re.sub(r"flag_base *= *\d+", f"flag_base = {base}", toml.read_text(encoding="utf-8")) + card, encoding="utf-8")
    p = root / "journeys.toml"
    p.write_text(f'[hub]\ncampaign = "town"\n{hub}\n{rows}', encoding="utf-8", newline="\n")
    return p


def _play(path, **kw) -> Built:
    """The whole file, installed as a deploy builds it. The player stands in the town's first room."""
    out = []
    for i, step in enumerate(journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps):
        out.append(path.parent / f"dist{i}")
        campaign.build_campaign(step.campaign_path, out=out[-1], flag_base=step.flag_base, own_text_blocks=True,
                                joined=step.joined)
    return Built(*out, **kw).enter(SQUARE, 0)


# ---------------------------------------------------------------- played
def test_the_stories_start_in_the_town_and_come_home_to_it(tmp_path):
    g = _play(_town(tmp_path))
    assert g.walk_out().at == INN and g.walk_out().at == SQUARE
    g.talk(AERIE, "Begin")
    assert (g.at, g.party) == (6000, [FREYA, STEINER])
    g.enter(6002, 7).enter(SQUARE, 0)
    assert (g.party, g["Global.UInt16[0]"]) == ([ZIDANE], 0)
    g.talk(VILLAGE).enter(SQUARE, END)
    g.talk(AERIE, "Continue")
    assert g.shown[-2][1][:2] == [AERIE, f"{VILLAGE} (finished)"] and (g.at, g["Global.Int16[2]"]) == (6002, 7)


def test_every_room_of_the_town_is_home(tmp_path):
    """Also for somebody who gets into the inn first, by a door of the story or with ~: the story is put away there."""
    g = _play(_town(tmp_path)).talk(AERIE, "Begin").enter(6002, 7).enter(INN, 0)
    assert (g.party, g["Global.UInt16[0]"], g[f"Global.Byte[{home.CURRENT_BYTE}]"]) == ([ZIDANE], 0, 0)
    g.walk_out().talk(AERIE, "Continue")
    assert (g.at, g["Global.Int16[2]"], g.party) == (6002, 7, [FREYA, STEINER])


def test_a_door_of_a_story_may_lead_into_any_room_of_the_town(tmp_path):
    """The inn is as good a way home as the square: what happens next is the same as with `to = "hub"`."""
    p = _town(tmp_path, stories=False)
    _aerie(tmp_path, extra={"YARD": DOOR.format(INN, 3), "HALL": DOOR.format('"end"', 0)})
    _village(tmp_path)
    assert _lint(p, rooms=True)[0] == []
    g = _play(p).talk(AERIE, "Begin").enter(6001, 5).walk_out()
    assert (g.at, g["Global.Int16[2]"], g.party) == (INN, 3, [ZIDANE])
    g.walk_out().talk(AERIE, "Continue").enter(6002, 0).walk_out()
    assert (g.at, g.flags(home.Record(1).done)) == (SQUARE, [1])


def test_another_room_of_the_town_offers_stories_and_waits_for_them(tmp_path):
    inn = KEEPER.format("mog", 400) + ('\n[[choice]]\nnpc = "mog"\nprompt = "Kupo?"\noptions = [{ journey = "village", '
                                       'requires_flag = "aerie.finished" }, { text = "Stay" }]\n')
    p = _town(tmp_path, inn=inn, menu=MENU + 'journeys = ["aerie"]\n')
    assert [w for w in _said(p) if "offers no row" in w or "locked" in w or "waits for" in w] == []
    g = _play(p).enter(INN, 0).talk("Stay")
    assert g.shown[-1][1] == ["Stay"]
    g.enter(SQUARE, 0).talk(AERIE, "Begin").enter(SQUARE, END).enter(INN, 0).talk(VILLAGE)
    assert g.at == 6100


@pytest.mark.parametrize("menu, inn, says", [
    ("", "", ["the hub offers no journey, so nobody can begin one there. Add a [journey_menu] to one of its rooms."]),
    ("", KEEPER.format("mog", 400) + MENU.replace("keeper", "mog"), []),
    ("", KEEPER.format("mog", 400) + MENU.replace("keeper", "mog") + 'journeys = ["aerie"]\n',
     ["the hub offers no row for journey 'village', and no other room does, so nobody can begin it."]),
])
def test_any_room_of_the_town_may_have_the_menu(tmp_path, menu, inn, says):
    said = [w for w in _said(_town(tmp_path, inn=inn, menu=menu)) if "offers no" in w]
    assert len(said) == len(says) and all(a.startswith(b) for a, b in zip(said, says)), said


def test_a_room_that_waits_for_ever_is_said_once(tmp_path):
    fan = '\n[[npc]]\nname = "fan"\nmodel = 220\npos = [400, -400]\nrequires_flag = {}\n'
    for n, room in enumerate(("square", "inn")):
        root = tmp_path / room
        root.mkdir()
        assert len([w for w in _said(_town(root, **{room: fan.format(9000 + n)})) if f"{9000 + n}" in w]) == 1


def test_what_was_done_in_the_town_stays_when_a_story_starts_over(tmp_path):
    """Its flags are nobody's to clear, also the one that lies among those of the first story."""
    p = _town(tmp_path, inn='\n[[chest]]\npos = [0, -400]\nitem = "Potion"\nflag = 8720\n', base=13000)
    g = _play(p)
    g["Global.Bit[8720]"] = g["Global.Bit[13000]"] = g["Global.Bit[8721]"] = 1
    g.talk(AERIE, "Begin").enter(SQUARE, 0).talk(AERIE, "Start over", "Yes, start over")
    assert g.flags(8720, 13000, 8721) == [1, 1, 0]


# ---------------------------------------------------------------- what the check says
def _said(path, **kw) -> list:
    errors, warnings = _lint(path, **{"rooms": True, **kw})
    assert errors == []
    return warnings


def test_a_town_passes_the_check(tmp_path):
    p = _town(tmp_path)
    assert not [w for w in _said(p) if "town" in w and "arrive here" not in w or "the hub's room" in w]
    man = journey.load_journeys(p)
    assert (man.hub_campaign, man.hub["id"], man.hub["name"], man.campaigns) == ("town", SQUARE, "SQUARE", ["aerie", "village", "town"])
    assert man.hub_room == tmp_path / "town" / "SQUARE" / "SQUARE.field.toml"
    plan = journey.render_journey_plan(man)
    assert "the hub is the campaign 'town': SQUARE, INN. The stories lead back to SQUARE." in plan and "6200..6201 (2 fields)" in plan


@pytest.mark.parametrize("hub, says", [
    ('[hub]\ncampaign = "nowhere"\n', "there is no campaign.toml at"),
    ('[hub]\ncampaign = ["town"]\n', "it is the folder of one campaign, in quotes"),
    ('[hub]\ncampaign = "town"\nroom = "town/INN/INN.field.toml"\n', "the hub is one or the other"),
    ('[hub]\ncampaign = "town"\nid = 4500\n', "take the id out of [hub]"),
    ('[hub]\nroom = "town/SQUARE/SQUARE.field.toml"\n', 'name it instead of the room: campaign = "town"'),
])
def test_what_the_hub_cant_say(tmp_path, hub, says):
    p = _town(tmp_path)
    p.write_text(hub + ROWS, encoding="utf-8")
    errors = _lint(p)[0]
    assert len(errors) == 1 and says in errors[0], errors


@pytest.mark.parametrize("change, says", [
    (("entry_field     = \"SQUARE\"", 'entry_field = "PIER"'), "its entry_field 'PIER' is none of its rooms"),
    (("[campaign]", "[campaign"), "its campaign.toml can't be read"),
])
def test_a_town_without_a_first_room(tmp_path, change, says):
    p, toml = _town(tmp_path), tmp_path / "town" / "campaign.toml"
    text = toml.read_text(encoding="utf-8")
    assert change[0] in text
    toml.write_text(text.replace(*change), encoding="utf-8")
    errors = _lint(p)[0]
    assert len(errors) == 1 and says in errors[0], errors


def test_an_empty_town_says_what_it_needs(tmp_path):
    p = _town(tmp_path)
    campaign.new_campaign("town", "FF9CustomMap-town", tmp_path / "town", id_base=SQUARE, on_existing="replace")
    assert "it has no room yet" in _lint(p)[0][0]


def test_the_town_is_no_story_too(tmp_path):
    p = _town(tmp_path, rows=ROWS + '\n[[journey]]\ncampaigns = ["town"]\n')
    assert ["is the hub, and in the journey 'town' too" in e for e in _lint(p)[0]] == [True]
    p = _town(tmp_path, card='\n[journey]\nname = "Town"\n')
    assert [w for w in _said(p) if "campaign 'town': its [journey] table has no effect here, because it is the hub" in w]
    with pytest.raises(journey.JourneyError, match="is the hub, so it can't be a story too"):
        journey.story_row(journey.load_journeys(p), ["town"])


@pytest.mark.parametrize("square, inn, says", [
    (DOOR.format(6001, 0), "", "the hub's room 'SQUARE': a door leads into field 6001, a room of the story 'aerie'"),
    ("", DOOR.format(6001, 0), "the hub's room 'INN': a door leads into field 6001, a room of the story 'aerie'"),
    ("", '\n[[ladder]]\nzone = [[0, -200], [9, -200], [9, -300], [0, -300]]\ntop_field = 50\n', "where the original game begins"),
])
def test_every_room_of_the_town_is_looked_at(tmp_path, square, inn, says):
    assert [says in w for w in _lint(_town(tmp_path, square=square, inn=inn))[1] if "the hub's room" in w] == [True]


@pytest.mark.parametrize("extra, says", [
    ({"id": 6000}, "field id 6000 is claimed by BOTH"),
    ({"name": "LIFT"}, "each have a room built as LIFT"),
    ({"flag": 9736 + 3}, "the hub and a journey use the same story flag"),
])
def test_it_shares_the_game_with_the_stories(tmp_path, extra, says):
    """Ids, names and flags: what is true between two stories is true for the town."""
    chest = '\n[[chest]]\npos = [0, -400]\nitem = "Potion"\nflag = {}\n'
    p = _town(tmp_path, inn=chest.format(extra["flag"]) if "flag" in extra else "")
    if "flag" in extra:
        gate = tmp_path / "village" / "GATE" / "GATE.field.toml"
        gate.write_text(gate.read_text(encoding="utf-8") + chest.format(extra["flag"]), encoding="utf-8")
    inn, toml = tmp_path / "town" / "INN" / "INN.field.toml", tmp_path / "town" / "campaign.toml"
    if "id" in extra:
        for f in (inn, toml):
            f.write_text(f.read_text(encoding="utf-8").replace(f"id = {INN}", f"id = {extra['id']}"), encoding="utf-8")
        assert "id = 6000" in toml.read_text(encoding="utf-8")
    if "name" in extra:
        inn.write_text(inn.read_text(encoding="utf-8").replace('name = "INN"', f'name = "{extra["name"]}"'), encoding="utf-8")
    assert any(says in e for e in _lint(p)[0]), _lint(p)[0]


def test_a_number_of_a_battle_is_said_once(tmp_path):
    """The town's first room is the hub, and it is a room of a campaign: that is one place, not two."""
    p = _town(tmp_path)
    _battle(tmp_path / "aerie" / "MOTH", SQUARE)
    plan = campaign.load_campaign(tmp_path / "aerie" / "campaign.toml")
    plan.battles = [campaign.Battle("MOTH/battle.toml")]
    (tmp_path / "aerie" / "campaign.toml").write_text(campaign.render_campaign_toml(plan), encoding="utf-8")
    said = [e for e in _lint(p)[0] if str(SQUARE) in e]
    assert len(said) == 1 and "town/SQUARE" in said[0] and "the hub" not in said[0], said


def test_new_game_comes_in_like_the_stories_do(tmp_path):
    """By entrance 0, for which a first room with arrivals of its own needs one."""
    p = _town(tmp_path, square="\n[[player.arrival]]\nentrance = 1\npos = [0, -300]\n")
    assert [w for w in _said(p) if "member SQUARE: inbound entrance 0 (from <campaign entry>" in w]


def test_another_mod_on_its_ids(tmp_path):
    """The rooms of the town are moved together. The advice for a hub that is one room, whose file has them, is another."""
    plan = journey.build_deploy_plan(journey.load_journeys(_town(tmp_path)))
    assert plan.folders == ["FF9CustomMap-town", "FF9CustomMap-aerie", "FF9CustomMap-village"]
    advice = "give this journey's campaign other ids and names (`ff9mapkit reid`)"
    assert journey.other_numbers(plan, [SQUARE], ["EVT_SQUARE"]) == journey.other_numbers(plan, [INN], []) == advice


def test_two_of_them_with_one_mod_folder(tmp_path):
    p, toml = _town(tmp_path), tmp_path / "town" / "campaign.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace("FF9CustomMap-town", "FF9CustomMap-aerie"), encoding="utf-8")
    assert [w for w in _said(p, one_folder=False) if "campaigns 'aerie', 'town' have the same mod_folder" in w]
    assert not [w for w in _said(p) if "mod_folder" in w]


def test_no_room_of_the_town_leads_home(tmp_path):
    p = _town(tmp_path, inn=DOOR.format('"hub"', 0))
    errors = _lint(p, rooms=True)[0]
    assert len(errors) == 1 and "this room is one of the hub's" in errors[0] and f"write its field id: {SQUARE}." in errors[0]


def test_an_older_file_says_when_the_flags_overlap(tmp_path):
    p = _town(tmp_path, base=8712)
    errors = _lint(p)[0]
    assert len(errors) == 1 and "campaigns 'aerie' and 'town' have some of the same story flags" in errors[0]
    savenumbers.new_flags(tmp_path / "town" / "campaign.toml").apply()
    assert _lint(p)[0] == []


# ---------------------------------------------------------------- one room, or the town, by itself
def test_a_room_by_itself_is_the_same_as_with_the_others(tmp_path):
    p = _town(tmp_path, inn='\n[[npc]]\nname = "fan"\nmodel = 220\npos = [400, -400]\nrequires_flag = "aerie.finished"\n')
    for name in ("SQUARE", "INN"):
        room = _load(tmp_path / "town" / name / f"{name}.field.toml")
        assert room.home.at_home and room.home.hub == SQUARE and [s.id for s in room.home.stories] == ["aerie", "village"]
        assert not [n for n in build.lint_logic(room) if "nothing here sets it" in n]
    town = tmp_path / "town"
    campaign.build_campaign(town / "campaign.toml", out=tmp_path / "alone")
    step = next(s for s in journey.build_deploy_plan(journey.load_journeys(p)).campaign_steps if s.is_hub)
    campaign.build_campaign(step.campaign_path, out=tmp_path / "with", flag_base=step.flag_base, own_text_blocks=True,
                            joined=step.joined)
    def files(root) -> dict:
        return {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob("*") if f.is_file() and f.suffix != ".json"}
    assert files(tmp_path / "with") == files(tmp_path / "alone") and len(files(tmp_path / "with")) > 10
    assert [stamp.read(tmp_path / d)["context"] for d in ("with", "alone")] == ["journey", "journey"]
    assert journey._hub_tables(journey.load_journeys(p)) is None          # its models and songs are among the campaigns' already


def test_the_stories_know_it(tmp_path):
    p = _town(tmp_path)
    assert journey.hub_with(tmp_path / "town").path == p.resolve() and journey.hub_with(tmp_path / "aerie") is None
    assert journey.hub_of(tmp_path / "town" / "SQUARE" / "SQUARE.field.toml").path == p.resolve()
    assert journey.hub_of(tmp_path / "town" / "INN" / "INN.field.toml") is None
    taken = journey.flags_near(tmp_path / "aerie").taken
    assert {13000, 13127} <= taken and 13128 not in taken


# ---------------------------------------------------------------- into the game
@pytest.mark.parametrize("single, folders", [
    (None, {"FF9CustomMap-aerie": {6000, 6001, 6002}, "FF9CustomMap-village": {6100, 6101}, "FF9CustomMap-town": {SQUARE, INN}}),
    ("", {"FF9CustomMap-square": {SQUARE, INN, 6000, 6001, 6002, 6100, 6101}}),
])
def test_the_deploy_installs_all_of_it(tmp_path, monkeypatch, capsys, single, folders):
    p = _town(tmp_path)
    assert _install(p, tmp_path, monkeypatch, single) == (0, folders)
    said = capsys.readouterr().out
    assert "the hub among them (town)" in said and not (tmp_path / "hub.field.toml").exists()
    for f in (tmp_path / "game").glob("FF9CustomMap-*/DictionaryPatch.txt"):
        lines = [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.startswith("FieldScene")]
        assert len(lines) == len(set(lines)) == len(folders[f.parent.name])
    order = re.search(r'FolderNames = (.*)', (tmp_path / "game" / "Memoria.ini").read_text(encoding="utf-8")).group(1)
    assert order.startswith('"FF9CustomMap-town"' if single is None else '"FF9CustomMap-square"')


def _fake_entry(monkeypatch):
    """New Game's own room, which is the game's: here a file that says where it leads."""
    monkeypatch.setattr(newgame, "entry_target", lambda root: next((int(f.read_text()) for f in newgame.override_paths(root)
                                                                    if f.is_file()), None))


def test_new_game_stays_where_it_is(tmp_path, monkeypatch):
    """The town's folder is replaced whole at every deploy, and it is the one that has the New Game entry."""
    p = _town(tmp_path)
    assert _install(p, tmp_path, monkeypatch, None)[0] == 0
    _fake_entry(monkeypatch)
    live = tmp_path / "game" / "FF9CustomMap-town"
    entry = newgame.override_paths(live)[0]
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(str(SQUARE), encoding="utf-8")
    kw = {"game": tmp_path / "game", "apply": True, "backups_dir": tmp_path / "b2", "reverts_dir": tmp_path / "r2", "verbose": False}
    assert deploy.deploy_journey(p, single_folder=None, **kw)["rc"] == 0 and entry.read_text(encoding="utf-8") == str(SQUARE)
    kw["backups_dir"] = tmp_path / "b3"
    alone = deploy.deploy_campaign(tmp_path / "town" / "campaign.toml", no_warp=True, **kw)
    assert alone["rc"] == 0 and entry.read_text(encoding="utf-8") == str(SQUARE)


def test_the_dry_run_names_every_step(tmp_path, capsys):
    p = _town(tmp_path)
    book = journey.render_deploy_playbook(journey.load_journeys(p), newgame="hub")
    assert "town/campaign.toml --apply --no-warp --mod-folder FF9CustomMap-town" in book and "assemble-journey" not in book
    assert "# 3. The hub is the campaign 'town', so step 1 has installed it into 'FF9CustomMap-town'" in book
    assert f"ff9mapkit newgame {SQUARE} --mod-folder FF9CustomMap-town" in book
    one = journey.render_deploy_playbook(journey.load_journeys(p), one_folder="FF9CustomMap-x")
    assert "# 1. Build aerie (3 rooms), village (2 rooms) and the hub, town (2 rooms)." in one
    assert main(["assemble-journey", str(p)]) == 0
    assert "the hub is your own campaign 'town'" in capsys.readouterr().out and not (tmp_path / "hub.field.toml").exists()


# ---------------------------------------------------------------- its files
def test_write_numbers_goes_through_the_town_too(tmp_path):
    p = _town(tmp_path, inn=EVENT)
    was = _automatic(_load(tmp_path / "town" / "INN" / "INN.field.toml"), build._FlagAlloc(13064))
    assert savenumbers.unwritten(p)
    savenumbers.write(p).apply()
    plan = campaign.load_campaign(tmp_path / "town" / "campaign.toml")
    assert plan.numbered and [m.flags for m in plan.members] == [(13000,), (13064,)]
    said = tomllib.loads((tmp_path / "town" / "INN" / "INN.field.toml").read_text(encoding="utf-8"))["event"][0]["flag"]
    assert was == [("event", said)] and 13064 <= said < 13128
    assert not savenumbers.unwritten(p) and _lint(p)[0] == []
    was = plan.members[1]                                                       # a row of the town alone that says none
    text = (tmp_path / "town" / "campaign.toml").read_text(encoding="utf-8")
    (tmp_path / "town" / "campaign.toml").write_text(text.replace(f"flags = {was.flags[0]}\n", ""), encoding="utf-8")
    assert savenumbers.unwritten(p)
    (tmp_path / "town" / "campaign.toml").write_text(text, encoding="utf-8")
    toml = tmp_path / "town" / "campaign.toml"                                  # from a room of it, or from the campaign: the same
    assert not savenumbers.write(toml).edits


def test_write_numbers_on_the_town_alone_is_the_whole_hub(tmp_path):
    """Its first room is written once, though it is the hub's room and one of a campaign's."""
    p = _town(tmp_path, square=EVENT)
    both = [savenumbers.write(f) for f in (p, tmp_path / "town" / "campaign.toml")]
    assert both[0].edits == both[1].edits
    files = [path.relative_to(tmp_path.resolve()).as_posix() for path, _was, _now in both[0].edits]
    assert sorted(files) == ["aerie/campaign.toml", "journeys.toml", "town/SQUARE/SQUARE.field.toml", "town/campaign.toml",
                             "village/campaign.toml"]
    assert len([line for line in both[0].tells if "SQUARE.field.toml" in line[0]]) == 1


def test_the_numbers_of_the_game_come_back_into_the_town(played, tmp_path):
    """A room put in at the top moves the others in an older file. What the game has goes into the rows."""
    toml = tmp_path / "town" / "campaign.toml"
    text = toml.read_text(encoding="utf-8")
    at = text.index("[[field]]")
    (tmp_path / "town" / "PIER").mkdir()
    (tmp_path / "town" / "PIER" / "PIER.field.toml").write_text(
        f'[field]\nid = 6202\nname = "PIER"\narea = 11\n\n{BODY}', encoding="utf-8")
    toml.write_text(text[:at] + '[[field]]\nname = "PIER"\nid = 6202\nsource = 0\nmode = "editable"\n'
                    'toml = "PIER/PIER.field.toml"\n\n' + text[at:], encoding="utf-8")
    kw = {"game": tmp_path / "game", "apply": True, "backups_dir": tmp_path / "b5", "reverts_dir": tmp_path / "r5", "verbose": False}
    assert deploy.deploy_journey(played, **kw)["rc"] == 2                          # it would move the inn's flags
    savenumbers.write(played, deploy.copies_in(tmp_path / "game")).apply()
    rows = {m.name: m.flags for m in campaign.load_campaign(toml).members}
    assert (rows["SQUARE"], rows["INN"]) == ((13000,), (13064,)) and rows["PIER"][0] not in range(13000, 13128)
    assert deploy.deploy_journey(played, **kw)["rc"] == 0


def test_a_story_that_goes_is_missed_in_every_room_of_the_town(tmp_path):
    inn = KEEPER.format("mog", 400) + '\n[[journey_menu]]\nnpc = "mog"\njourneys = ["village"]\n'
    said = rearrange.take_out_story(_town(tmp_path, inn=inn, menu=MENU + 'journeys = ["village", "aerie"]\n'), "village").says
    assert said[0].startswith("town/SQUARE and town/INN name it in a menu. Take it out there too"), said


def test_a_room_of_the_town_gets_another_name(tmp_path):
    p = _town(tmp_path)
    toml = tmp_path / "town" / "campaign.toml"
    rearrange.rename_room(toml, "SQUARE", "PLAZA").apply()
    man = journey.load_journeys(p)
    assert man.hub_wrong == "" and man.hub["name"] == "PLAZA" and _lint(p)[0] == []


# ---------------------------------------------------------------- a hub that is one room gets more
def _automatic(room, alloc) -> list:
    """The story flags that the build gives to the rows of a room that say none."""
    return [(r.table, r.slot) for r in build.unnumbered_rows(room.raw, alloc)]


def _one_room(root, extra=EVENT, keys="", **kw):
    _aerie(root)
    _village(root)
    return _own_hub(root, ROWS, KEEPER.format("keeper", 400) + MENU + extra, keys=keys, **kw)


def test_the_hubs_room_becomes_the_first_of_a_campaign(tmp_path, capsys):
    p = _one_room(tmp_path, keys='# where it begins\nwords = { stay = "Bleib" }')
    p.write_text(p.read_text(encoding="utf-8").replace('field.toml"\n', 'field.toml"   # my own room\n', 1), encoding="utf-8")
    was = _load(tmp_path / "HOME" / "HOME.field.toml")
    [(_table, flag)] = _automatic(was, build._FlagAlloc.for_project(was))
    assert main(["convert-journey", str(p), "--more-rooms"]) == 0 and not (tmp_path / "HOME" / "campaign.toml").exists()
    assert main(["convert-journey", str(p), "--more-rooms", "--apply"]) == 0
    man = journey.load_journeys(p)
    assert (man.hub_campaign, man.hub["id"], man.hub["name"]) == ("HOME", 4500, "HOME") and man.hub["words"] == {"stay": "Bleib"}
    assert "# where it begins" in p.read_text(encoding="utf-8") and "# my own room" in p.read_text(encoding="utf-8") and "room =" not in p.read_text(encoding="utf-8")
    plan = campaign.load_campaign(tmp_path / "HOME" / "campaign.toml")
    assert (plan.entry_name, plan.mod_folder, plan.numbered) == ("HOME", "FF9CustomMap-home", True)
    assert tomllib.loads((tmp_path / "HOME" / "HOME.field.toml").read_text(encoding="utf-8"))["event"][0]["flag"] == flag
    assert _lint(p, rooms=True)[0] == []
    campaign.add_field(plan, tmp_path / "HOME", name="INN")
    assert _lint(p, rooms=True)[0] == [] and journey.load_journeys(p).campaigns[-1] == "HOME"
    g = _play_at(p, 4500).talk(AERIE, "Begin").enter(4501, 0)
    assert g.party == [ZIDANE]


def _play_at(path, room) -> Built:
    out = []
    for i, step in enumerate(journey.build_deploy_plan(journey.load_journeys(path)).campaign_steps):
        out.append(path.parent / f"dist{i}")
        campaign.build_campaign(step.campaign_path, out=out[-1], flag_base=step.flag_base, own_text_blocks=True,
                                joined=step.joined)
    return Built(*out).enter(room, 0)


def test_it_goes_into_the_folder_that_the_game_has_it_in(tmp_path, monkeypatch):
    p = _one_room(tmp_path)
    assert _install(p, tmp_path, monkeypatch, None)[1]["FF9CustomMap-home"] == {4500}
    journeyconvert.apply(journeyconvert.more_rooms(p))
    campaign.add_field(campaign.load_campaign(tmp_path / "HOME" / "campaign.toml"), tmp_path / "HOME", name="INN")
    monkeypatch.setattr(campaign, "missing_assets", lambda *a, **k: [])
    kw = {"game": tmp_path / "game", "apply": True, "backups_dir": tmp_path / "b2", "reverts_dir": tmp_path / "r2", "verbose": False}
    assert deploy.deploy_journey(p, single_folder=None, **kw)["rc"] == 0
    from ff9mapkit.deploystack import dictionary_ids_at
    assert set(dictionary_ids_at(tmp_path / "game" / "FF9CustomMap-home")) == {4500, 4501}


def test_what_stands_in_the_way_is_said(tmp_path):
    p = _one_room(tmp_path)
    room = tmp_path / "HOME" / "HOME.field.toml"
    (tmp_path / "home.field.toml").write_text(room.read_text(encoding="utf-8"), encoding="utf-8")
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("HOME/HOME.field.toml", "home.field.toml"), encoding="utf-8")
    with pytest.raises(journey.JourneyError, match="A campaign has a folder of its own"):
        journeyconvert.more_rooms(p)
    p.write_text(text, encoding="utf-8")
    campaign.new_campaign("other", "FF9CustomMap-other", tmp_path / "HOME", id_base=9000)
    other = (tmp_path / "HOME" / "campaign.toml").read_bytes()
    with pytest.raises(journey.JourneyError, match="There is a campaign.toml in .* already"):
        journeyconvert.more_rooms(p)
    assert (tmp_path / "HOME" / "campaign.toml").read_bytes() == other
    p.write_text('[hub]\nid = 4500\nname = "H"\narea = 21\nborrow_bg = "GRGR_MAP420_GR_CEN_0"\n' + ROWS, encoding="utf-8")
    with pytest.raises(journey.JourneyError, match="Make a room of it first"):
        journeyconvert.more_rooms(p)
    p.write_text(text.replace('["village"]', '["not_there"]'), encoding="utf-8")
    with pytest.raises(journeyconvert.NotYet):
        journeyconvert.more_rooms(p)
    p = _town(tmp_path, stories=False)
    with pytest.raises(journey.JourneyError, match="The hub is a campaign already, 'town'"):
        journeyconvert.more_rooms(p)


def test_a_single_room_beside_a_town_is_no_part_of_it(tmp_path):
    _town(tmp_path)
    pier = _load(_room(tmp_path, KEEPER.format("mog", 400) + MENU.replace("keeper", "mog"), fid=4600, name="PIER", folder="PIER"))
    assert not pier.home.at_home and [s.id for s in pier.home.stories] == ["aerie", "village"]


def test_what_the_deploy_gets_from_the_game_is_no_remark(tmp_path):
    """As for a hub that is one room: its camera comes with the deploy. The campaign alone has nobody who gets it."""
    p = _one_room(tmp_path)
    room = tmp_path / "HOME" / "HOME.field.toml"
    text = room.read_text(encoding="utf-8").replace("area = 11", 'area = 21\nborrow_bg = "GRGR_MAP420_GR_CEN_0"')
    room.write_text(text.replace("pitch = 45", 'borrow = "camera.bgx"'), encoding="utf-8")
    journeyconvert.apply(journeyconvert.more_rooms(p))
    assert not [w for w in _said(p) if "camera" in w]
    alone = campaign.lint_campaign(campaign.load_campaign(tmp_path / "HOME" / "campaign.toml"), tmp_path / "HOME", rooms=True)[1]
    assert [w for w in alone if "camera.bgx" in w and "The build needs it" in w]


def test_the_deploy_gets_it_for_every_room_before_it_builds(tmp_path, monkeypatch, capsys):
    """And touches nothing of the game's when it can't."""
    p, asked = _town(tmp_path), []

    def provide(room, *, game=None, force=False, people=True):
        asked.append((room.name, people))
        if len(asked) == fails:
            raise RuntimeError("no camera of field 420")
        return [f"got the camera of {room.name}"]
    monkeypatch.setattr(deploy.hubroom, "provide", provide)
    fails = 2
    assert _install(p, tmp_path, monkeypatch, None) == (2, {})
    said = capsys.readouterr()
    assert "no game files touched): the hub does not build -- no camera of field 420" in said.err
    assert asked == [("SQUARE.field.toml", True), ("SQUARE.field.toml", False)]
    fails, asked[:] = 0, []
    for single in (None, ""):
        assert deploy.deploy_journey(p, game=tmp_path / "game", apply=True, single_folder=single, backups_dir=tmp_path / f"b{single}",
                                     reverts_dir=tmp_path / f"r{single}", verbose=True)["rc"] == 0
        assert [name for name, people in asked if not people] == ["SQUARE.field.toml", "INN.field.toml"]
        asked.clear()
    assert "got the camera of INN.field.toml" in capsys.readouterr().out


# ---------------------------------------------------------------- one of its rooms, deployed by itself
@pytest.fixture
def played(tmp_path, monkeypatch, capsys):
    """The town and its stories in the game."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    p = _town(tmp_path)
    assert _install(p, tmp_path, monkeypatch, None)[0] == 0
    capsys.readouterr()
    return p


def _alone(root, name) -> int:
    return deployfield.plan_field_at_id(root / "town" / name / f"{name}.field.toml", field_id={"SQUARE": SQUARE, "INN": INN}[name],
                                        name=name, mod_folder=None, reverts_dir=root / "r3", game=root / "game")["rc"]


@pytest.mark.parametrize("name", ["SQUARE", "INN"])
def test_one_room_goes_where_the_town_is(played, tmp_path, capsys, name):
    assert _alone(tmp_path, name) == 0
    said = capsys.readouterr()
    assert "so that is where this goes" in said.out and "FF9CustomMap-town" in said.out, said.out


@pytest.mark.parametrize("name", ["SQUARE", "INN"])
def test_a_room_that_counts_the_stories_otherwise_is_refused(played, tmp_path, capsys, name):
    """Whoever gets in from a story has their place in it put away, by the story's number: in the inn as in the square."""
    rows = "\n\n".join(reversed(ROWS.strip().split("\n\n"))) + "\n"
    played.write_text(played.read_text(encoding="utf-8").replace(ROWS, rows), encoding="utf-8")
    assert _alone(tmp_path, name) == 2
    assert "look for the player's place in the wrong one" in capsys.readouterr().err


def test_what_is_not_in_the_game_yet_is_said_where_it_can_be_picked(played, tmp_path, capsys):
    shutil.rmtree(tmp_path / "game" / "FF9CustomMap-village")
    assert [(_alone(tmp_path, name), "is not in the game yet" in capsys.readouterr().out) for name in ("SQUARE", "INN")] == [
        (0, True), (0, False)]


def _campaign_alone(root, **kw) -> dict:
    return deploy.deploy_campaign(root / "town" / "campaign.toml", game=root / "game", backups_dir=root / "b4",
                                  reverts_dir=root / "r4", **kw)


def test_the_town_without_its_stories_says_what_the_game_lacks(played, tmp_path, capsys):
    assert _campaign_alone(tmp_path)["rc"] == 0 and "not in the game yet" not in capsys.readouterr().out
    shutil.rmtree(tmp_path / "game" / "FF9CustomMap-village")
    assert _campaign_alone(tmp_path)["rc"] == 0
    assert "warn: village is not in the game yet: picking it opens a black screen. Deploy the hub with its stories: ff9mapkit "\
           "deploy-journey" in capsys.readouterr().out
    rows = "\n\n".join(reversed(ROWS.strip().split("\n\n"))) + "\n"
    played.write_text(played.read_text(encoding="utf-8").replace(ROWS, rows), encoding="utf-8")
    assert _campaign_alone(tmp_path)["rc"] == 2 and "--apply would stop here: the game's copy of " in capsys.readouterr().err
    assert _campaign_alone(tmp_path, allow_reflow=True)["rc"] == 0

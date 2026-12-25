"""`ff9mapkit new-hub`: the hub that the app's New Journey makes, from the command line, and the field id that it gets from
its name. What the two files hold and how a deploy finishes the room is in test_hubroom.py."""
from __future__ import annotations

from pathlib import Path

import pytest

from ff9mapkit import campaign, health, hub, journey, pack, refarc
from ff9mapkit.cli import main

from .test_journey_doors import BODY
from .test_journeystart import _campaign
from .test_startcard import CARD, _aerie, _village

SKY = "GRGR_MAP420_GR_CEN_0"


@pytest.fixture(autouse=True)
def _no_real_install(monkeypatch):
    """A new hub's id keeps clear of what is in the game: here that is nothing."""
    monkeypatch.setattr(health, "find_game", lambda *_a: (None, ""))


def _files(root) -> list:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_it_makes_the_files_that_the_app_makes(tmp_path, capsys):
    _aerie(tmp_path, CARD)
    _village(tmp_path)
    _campaign(tmp_path, "cave", 6200, ["MOUTH"], extra={"MOUTH": BODY})
    _campaign(tmp_path, "spare", 6300, ["NOOK"])
    assert main(["new-hub", str(tmp_path), "--name", "My Hub", "--id", "4700", "--borrow-bg", SKY,
                 "--story", "aerie", "--story", "village", "cave"]) == 0
    same = journey.new_hub(hub_name="My Hub", hub_id=4700, borrow_bg=SKY,
                           journeys=[{"campaigns": ["aerie"]}, {"campaigns": ["village", "cave"]}])
    path, room = tmp_path / "journeys.toml", tmp_path / "My_Hub/my_hub.field.toml"
    assert (path.read_text(encoding="utf-8"), room.read_text(encoding="utf-8")) == (same.journeys, same.room_text)
    assert capsys.readouterr().out.splitlines() == [
        f"created the hub My_Hub (field 4700): {path}, and its room {room}",
        "  story: Highgale Heights  (aerie)", "  story: village  (village, cave)",
        '  not in it: spare. For a story of its own, add to journeys.toml:  [[journey]]  campaigns = ["spare"]  save = 3',
        'Next: a [journey] table in its campaign.toml says how a story starts, and a door with to = "hub" leads back '
        "(docs/JOURNEYS.md).",
        f"Then: ff9mapkit lint-journey {path}", f"      ff9mapkit deploy-journey {path} --newgame hub --apply"]
    assert main(["lint-journey", str(path)]) == 0


def test_a_hub_without_a_story_yet(tmp_path, capsys):
    """In a folder that is not there either: the plan comes first, the campaigns after it."""
    assert main(["new-hub", str(tmp_path / "mine"), "--name", "Home"]) == 0
    out = capsys.readouterr().out
    assert _files(tmp_path / "mine") == ["Home/home.field.toml", "journeys.toml"] and "story:" not in out and "not in it" not in out
    made = journey.load_journeys(tmp_path / "mine" / "journeys.toml").hub
    assert (made["id"], made["name"]) == (hub.own_id("Home"), "Home") and f"(field {made['id']})" in out


# ---------------------------------------------------------------- its field id
def test_a_hubs_id_comes_from_its_name():
    """Every new hub was field 4600, so two of them in one game showed one room."""
    ids = {name: hub.own_id(name) for name in ("Home", "My Hub", "World Hub", "Sky Lobby", "Harbor")}
    assert len(set(ids.values())) == 5
    assert hub.own_id("MY_HUB") == hub.own_id("my hub!") == ids["My Hub"]                 # the same folder and files as well
    # a campaign's rooms count up from the start of a block, and an arc's forked regions start above
    assert all(i % pack.BLOCK_SIZE >= 50 and pack.CUSTOM_ID_MIN < i < refarc.DEFAULT_ID_BASE for i in ids.values())


def test_a_hubs_id_is_not_one_that_is_taken():
    first = hub.own_id("Home")
    assert hub.own_id("Home", {first}) == first + 1
    every = [i for i in range(4000, hub.ID_END) if i % 100 >= 50]
    assert hub.own_id("Home", set(every) - {4050}) == 4050                                # past the last one: from the first
    with pytest.raises(ValueError, match="type one yourself"):
        hub.own_id("Home", every)


def test_a_new_hub_keeps_clear_of_the_campaigns_beside_it_and_of_the_game(tmp_path, monkeypatch, capsys):
    usual = hub.own_id("Home")
    block = usual - usual % 100
    _campaign(tmp_path, "aerie", block, ["LIFT"])                                         # room 60 of it would be the hub
    beside = journey.free_hub_id("Home", tmp_path)
    assert not block <= beside < block + 100
    mod = tmp_path / "game" / "SomeMod"
    mod.mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text(f"FieldScene {beside} 11 A A {beside}\n", encoding="utf-8")
    monkeypatch.setattr(health, "find_game", lambda *_a: (tmp_path / "game", ""))
    assert main(["new-hub", str(tmp_path), "--name", "Home", "--story", "aerie"]) == 0
    assert journey.load_journeys(tmp_path / "journeys.toml").hub["id"] == beside + 1
    assert f"(field {beside + 1})" in capsys.readouterr().out


def test_a_campaign_made_after_the_hub_keeps_clear_of_it(tmp_path):
    base, _why = campaign.free_id_base("Cave", tmp_path / "cave")
    journey.new_hub(hub_name="Home", hub_id=base + 60).write(tmp_path)
    assert campaign.free_id_base("Cave", tmp_path / "cave")[0] != base


def test_an_arcs_hub_keeps_clear_of_the_arcs_bands():
    aset = refarc.load_reference_arcs()
    usual = hub.own_id("FF9 Disc 1")
    assert refarc.hub_id_for(aset, "FF9 Disc 1") == usual
    moved = refarc.hub_id_for(aset, "FF9 Disc 1", id_base=usual - 100)
    bands = [refarc.arc_id_base(i, base=usual - 100) for i in range(len(aset.arcs))]
    assert not any(lo <= moved < lo + refarc.ARC_ID_SPAN for lo in bands)
    assert f"id = {moved} " in refarc.render_arc_journey_toml(aset, id_base=usual - 100)


def test_a_hub_without_a_name_is_called_after_its_first_story(tmp_path):
    """The app does so for an empty box. All of them were "World Hub", and two hubs of one name can't be in one game."""
    _aerie(tmp_path, CARD)
    _village(tmp_path)
    assert journey.hub_name_for(tmp_path, [["aerie"], ["village"]]) == "Highgale Heights Hub"
    assert journey.hub_name_for(tmp_path, [["village"]]) == "village Hub"
    assert journey.hub_name_for(tmp_path, []) == "World Hub"


@pytest.mark.parametrize("typed", ["aerie", "proj/aerie", "{}/proj/aerie", "proj/aerie/campaign.toml", "aerie/campaign.toml"])
def test_a_story_is_named_from_where_the_shell_is_too(tmp_path, monkeypatch, typed):
    """Tab completes a folder from there, and `dir` may be another one."""
    root = tmp_path / "proj"
    root.mkdir()
    _aerie(root)
    monkeypatch.chdir(tmp_path)
    assert main(["new-hub", "proj", "--name", "Home", "--story", typed.format(tmp_path.as_posix())]) == 0
    assert [j.campaigns for j in journey.load_journeys(root / "journeys.toml").journeys] == [["aerie"]]


def test_a_story_is_named_from_the_hubs_folder_first(tmp_path, monkeypatch):
    """The shell stands in one of the campaigns, where there is no `aerie`."""
    monkeypatch.chdir(_aerie(tmp_path))
    assert main(["new-hub", "..", "--name", "Home", "--story", "aerie"]) == 0
    assert journey.load_journeys(tmp_path / "journeys.toml").journeys[0].campaigns == ["aerie"]


@pytest.mark.parametrize("argv, says", [
    (["--story", "nowhere"], "There is no campaign in"),
    (["--story", "aerie", "--story", "aerie"], "'aerie' is named twice"),
    (["--story", "../else"], "There is no campaign in"),
    (["--story", "a/b/deep"], "is too far from"),
    (["--id", "9005"], "--id 9005 is in the world-map hole"),
    (["--id", "300"], "--id 300 out of the custom band"),
    (["--borrow-bg", "GRGR_MAP420"], f"Did you mean {SKY}"),
])
def test_what_can_not_be_is_said_and_nothing_is_written(tmp_path, capsys, argv, says):
    _aerie(tmp_path)
    (tmp_path / "a/b").mkdir(parents=True)
    _campaign(tmp_path / "a/b", "deep", 6200, ["MOUTH"])
    before = _files(tmp_path)
    assert main(["new-hub", str(tmp_path), "--name", "Home", *argv]) == 2
    out = capsys.readouterr()
    assert says in out.err and out.out == "" and _files(tmp_path) == before


@pytest.mark.parametrize("there", ["journeys.toml", "Home/home.field.toml", "Home/campaign.toml"])
def test_it_writes_over_nothing(tmp_path, capsys, there):
    p = Path(tmp_path / there)
    p.parent.mkdir(exist_ok=True)
    p.write_text("mine", encoding="utf-8")
    assert main(["new-hub", str(tmp_path), "--name", "Home"]) == 2
    assert capsys.readouterr().err == f"{p} is there already. Nothing was written.\n"
    assert _files(tmp_path) == [there] and p.read_text(encoding="utf-8") == "mine"

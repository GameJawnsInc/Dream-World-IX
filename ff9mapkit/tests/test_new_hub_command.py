"""`ff9mapkit new-hub`: the hub that the app's New Journey makes, from the command line. What the two files hold and how a
deploy finishes the room is in test_hubroom.py."""
from __future__ import annotations

from pathlib import Path

import pytest

from ff9mapkit import journey
from ff9mapkit.cli import main

from .test_journey_doors import BODY
from .test_journeystart import _campaign
from .test_startcard import CARD, _aerie, _village

SKY = "GRGR_MAP420_GR_CEN_0"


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
    hub = journey.load_journeys(tmp_path / "mine" / "journeys.toml").hub
    assert (hub["id"], hub["name"]) == (4600, "Home")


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

"""A campaign's own battles on their way into the game and into a zip: what the deploys, `pack` and a room deployed by
itself say about them, and the same battle in two mod folders (deploystack.same_rooms).

The installs are real ones into a made-up game folder; only the scripts are stood in for, except where a test reads the
battle numbers out of them."""
from __future__ import annotations

import pytest

from ff9mapkit import build, campaign, deploy, deployfield, eventscan, pack
from ff9mapkit.battle import deploy as battle_deploy
from ff9mapkit.battle.build import BattleProject, build_battle_mod
from ff9mapkit.config import ModLayout
from ff9mapkit.deploystack import (battles_in, battles_missing, check_id_collisions, check_name_collisions,
                                   dictionary_ids_at, eb_names_at, other_battle_maps, rooms_at, same_rooms, same_rooms_note)

from ._playthrough import stand_in
from .test_campaign_battles import FIGHT, TUNED, _battle, _lamp, _plan, _say
from .test_home_hub import KEEPER, MENU, _camera, _own_hub, _room
from .test_hub_room_deploy import HUB, SHARED, _files, _listed, _load
from .test_journey_doors import _game
from .test_same_rooms import _patch, _said
from .test_startcard import HUB_ID

LAMP, RAIN = "FF9CustomMap-lamp", "FF9CustomMap-rain"
MOTH = "BattleScene 31720 LAMP_MOTH BBG_B320"
BUILD_SCRIPT = build.build_script                                             # _game puts an empty one in its place
ROWS = '[[journey]]\ncampaigns = ["lamp"]\n\n[[journey]]\ncampaigns = ["rain"]\n'


@pytest.fixture
def moth(tmp_path, monkeypatch):
    """A campaign of two rooms with a boss of its own, and a game with an empty shared folder."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    cdir = _lamp(tmp_path, "MOTH/battle.toml")
    _battle(cdir / "MOTH", more=TUNED)
    _load(_game(tmp_path, monkeypatch), SHARED, "MoguriMain")
    return cdir


def _install(cdir, n=0, **kw):
    root = cdir.parent
    return deploy.deploy_campaign(cdir / "campaign.toml", game=root / "game", apply=kw.pop("apply", True), no_warp=True,
                                  backups_dir=root / f"b{n}", reverts_dir=root / f"r{n}", **kw)["rc"]


def _put(game, folder, toml):
    """What a deploy of the battle by itself leaves in a mod folder."""
    build_battle_mod([BattleProject.load(toml)], game / folder)


# ---------------------------------------------------------------- the deploy of a campaign
def test_a_campaign_installs_its_battle_and_takes_it_out_again(moth, capsys):
    game = moth.parent / "game"
    assert _install(moth, apply=False) == 0
    assert "battles              -- 1 (LAMP_MOTH 31720)" in _said(capsys) and not (game / LAMP).exists()
    assert _install(moth) == 0
    assert dictionary_ids_at(game / LAMP)[31720] == ("BattleScene", "LAMP_MOTH") and battles_in(game) == {31720: LAMP}
    assert ModLayout(game / LAMP).battlemap_dir("BBG_B320").is_dir() and "EVT_BATTLE_LAMP_MOTH" in eb_names_at(game / LAMP)
    assert "31720" not in _said(capsys).replace("LAMP_MOTH 31720", "")       # nothing to warn of
    _say(moth)
    assert _install(moth, 1) == 0                                            # taken out of the campaign: out of the game
    assert battles_in(game) == {} and not ModLayout(game / LAMP).battlemap_all_dir.exists()


def test_the_same_battle_below_it_is_no_collision(moth, capsys):
    """Its author deployed it by itself into the folder that everybody shares, long before the campaign listed it."""
    game = moth.parent / "game"
    _put(game, SHARED, moth / "MOTH/battle.toml")
    before = _files(game / SHARED)
    for n, apply in enumerate((False, True)):
        assert _install(moth, n, apply=apply) == 0
        said = _said(capsys)
        assert "COLLISION" not in said and "made differently" not in said
        assert (f"note: '{SHARED}' has LAMP_MOTH too. The game uses the folder that stands higher in Memoria.ini, which is "
                f"'{LAMP}'. While it is in the list, a battle that you deploy into '{SHARED}' alone does not show.") in said
    assert _listed(game) == [LAMP, SHARED, "MoguriMain"] and _files(game / SHARED) == before


@pytest.mark.parametrize("theirs, says", [
    ("BattleScene 31720 ELSE BBG_B321", ["ID COLLISION", "id 31720", "But if LAMP_MOTH is the battle that was called ELSE, "
                                         f"undo the old deploy into '{SHARED}', or give it back its old scene_name."]),
    ("BattleScene 31799 LAMP_MOTH BBG_B321", ["NAME COLLISION", "EVT_BATTLE_LAMP_MOTH", "gets another scene_name in its"]),
    ("FieldScene 31720 11 ELSE ELSE 31720", ["ID COLLISION", "id 31720"]),
])
def test_another_one_on_its_number_or_name_is(moth, capsys, theirs, says):
    game = moth.parent / "game"
    _patch(game, SHARED, theirs)
    kind, _n, name, *_ = theirs.split()
    if kind == "BattleScene":
        eb = ModLayout(game / SHARED).battle_eb_path("us", name)
        eb.parent.mkdir(parents=True)
        eb.write_bytes(b"\0")
    assert _install(moth) == 2
    said = _said(capsys)
    assert all(s in said for s in says) and not (game / LAMP).exists()


@pytest.mark.parametrize("order, says", [
    ([LAMP, SHARED], f"uses the one in '{LAMP}', which stands higher, so the other folder's battles are fought on the wrong map."),
    ([SHARED, LAMP], f"uses the one in '{SHARED}', which stands higher, so the other folder's battles are fought on the wrong"),
    ([SHARED], "goes by the order of its mod list, so one of the two folders' battles would be fought on the wrong map."),
])
def test_two_battles_on_one_map_number(moth, order, says):
    """The numbers of maps are nobody's list: two authors can both begin with 320, and the higher folder's map wins."""
    root, game = moth.parent, moth.parent / "game"
    _put(root, "dist", moth / "MOTH/battle.toml")
    _put(game, SHARED, _battle(root / "BEE", 31790, "ELSE_BEE", shape="; another map\n"))
    said = other_battle_maps(game, LAMP, root / "dist", order)
    assert said.startswith(f"'{SHARED}' has the battle map BBG_B320 too, made differently. The game ") and says in said
    _put(game, SHARED, _battle(root / "BEE", 31790, "ELSE_BEE"))
    (ModLayout(game / SHARED).battlemap_dir("BBG_B320") / "image0.png").write_bytes(b"PNG LAMP_MOTH")
    assert other_battle_maps(game, LAMP, root / "dist", order) is None        # the same map: nothing is wrong


# ---------------------------------------------------------------- the rule
def test_a_battle_in_two_folders_is_one_battle(tmp_path):
    _patch(tmp_path, "Low", "FieldScene 6000 11 LIFT LIFT 6000", MOTH, "BattleScene 31721 ELSE BBG_B321")
    ours = {6000: ("FieldScene", "LIFT"), 31720: ("BattleScene", "LAMP_MOTH"), 31721: ("BattleScene", "LAMP_OWL")}
    same = same_rooms(tmp_path, "Us", ours, ["Us", "Low"])
    assert [(s.rooms, s.battles, s.others, s.what) for s in same] == [
        (((6000, "LIFT"), (31720, "LAMP_MOTH")), 1, 1, "rooms and battles")]
    kw = {"folder_names": ["Us", "Low"], "same": same}
    assert [c.field_id for c in check_id_collisions(tmp_path, "Us", ours, **kw)] == [31721]
    assert check_name_collisions(tmp_path, "Us", {"EVT_LIFT", "EVT_BATTLE_LAMP_MOTH"}, set(), **kw) == []
    note = same_rooms_note(same, "Us")
    assert "'Low' has 2 of these rooms and battles too (LIFT, LAMP_MOTH)." in note
    assert "a room or a battle that you deploy into 'Low' alone does not show" in note


# ---------------------------------------------------------------- the deploy of a journey
@pytest.fixture
def stories(moth, tmp_path):
    """Two stories with a battle each, and their hub."""
    rain = _lamp(tmp_path, "OWL/battle.toml", folder="rain", first=6100, extra=FIGHT.format(31721))
    _battle(rain / "OWL", 31721, "RAIN_OWL", "BBG_B321", more=TUNED.replace("Moth", "Owl"))
    return _own_hub(tmp_path, ROWS, KEEPER.format("keeper", 400) + MENU)


def _journey(path, single, n=0, *, apply=True, **kw):
    root = path.parent
    return deploy.deploy_journey(path, game=root / "game", apply=apply, single_folder=single, backups_dir=root / f"b{n}",
                                 reverts_dir=root / f"r{n}", **kw)["rc"]


@pytest.mark.parametrize("single, folders", [("", {HUB: {31720, 31721}}), (None, {LAMP: {31720}, RAIN: {31721}, HUB: set()})])
def test_a_journey_installs_the_battles_of_its_stories(stories, capsys, single, folders):
    """...also over copies that their author had deployed by themselves."""
    game = stories.parent / "game"
    for toml in ("lamp/MOTH", "rain/OWL"):
        _put(game, SHARED, stories.parent / toml / "battle.toml")
    before = _files(game / SHARED)
    for apply in (False, True):
        assert _journey(stories, single, apply=apply) == 0
        said = _said(capsys)
        assert "COLLISION" not in said and "made differently" not in said and "breaks off" not in said
        assert "a battle that you deploy into" in said
    assert {f: {i for i, who in dictionary_ids_at(game / f).items() if who[0] == "BattleScene"} for f in folders} == folders
    assert _files(game / SHARED) == before
    for f, numbers in folders.items():
        assert "".join((game / f / "BattlePatch.txt").read_text(encoding="utf-8").count("AnyEnemyByName") * "x"
                       if numbers else "") == "x" * len(numbers)


@pytest.mark.parametrize("single", ["", None])
@pytest.mark.parametrize("theirs, fix", [
    ("BattleScene 31721 ELSE BBG_B399", "give battle RAIN_OWL another scene_id in its battle.toml, and the rooms that start "
                                        "it the new number."),
    ("BattleScene 31799 RAIN_OWL BBG_B399", "give battle RAIN_OWL another scene_name in its battle.toml."),
])
def test_a_battle_of_somebody_else_stops_it_with_the_battle_s_own_cure(stories, capsys, single, theirs, fix):
    """Other ids for the campaign's rooms, which was the only advice, would not have helped."""
    game = stories.parent / "game"
    _patch(game, SHARED, theirs)
    eb = ModLayout(game / SHARED).battle_eb_path("us", theirs.split()[2])
    eb.parent.mkdir(parents=True)
    eb.write_bytes(b"\0")
    for apply in (False, True):
        assert _journey(stories, single, apply=apply) == 2
        said = _said(capsys)
        assert fix in said.replace("Give battle", "give battle") and "reid" not in said
        assert [d.name for d in game.glob("FF9CustomMap*/")] == [SHARED]


# ---------------------------------------------------------------- a room, or a battle, deployed by itself
def _room_alone(cdir, folder, n=0, **kw):
    root = cdir.parent
    return deployfield.deploy_field_at_id(cdir / "LAMP_1/LAMP_1.field.toml", field_id=6001, name="LAMP_1", mod_folder=folder,
                                          game=root / "game", backups_dir=root / f"b{n}", reverts_dir=root / "r", **kw)["rc"]


@pytest.fixture
def scripts(monkeypatch):
    """The rooms' own scripts, as far as this machine can build them: the battle numbers are read out of those."""
    return lambda: (monkeypatch.setattr(build, "build_script", BUILD_SCRIPT), stand_in(monkeypatch))


def test_a_room_deployed_alone_says_which_battle_the_game_lacks(moth, scripts, capsys):
    scripts()
    game = moth.parent / "game"
    lacks = "!! This room starts battle 31720, and no mod in the game's list has it. Deploy its battle.toml too"
    assert _room_alone(moth, SHARED) == 0 and lacks in _said(capsys)
    _put(game, "FF9CustomMap-mine", moth / "MOTH/battle.toml")
    assert _room_alone(moth, SHARED, 1) == 0 and lacks in _said(capsys)      # the game doesn't load that folder
    _load(game, SHARED, "FF9CustomMap-mine")
    assert _room_alone(moth, SHARED, 2) == 0 and "31720" not in _said(capsys)


def test_a_battle_deployed_alone_is_not_its_own_collision(moth, capsys):
    root, game, toml = moth.parent, moth.parent / "game", moth / "MOTH/battle.toml"
    _put(game, SHARED, toml)
    kw = {"mod_folder": "FF9CustomMap-mine", "game": game, "reverts_dir": root / "r"}
    battle_deploy.deploy_battle(toml, backups_dir=root / "b0", **kw)
    said = _said(capsys)
    assert "COLLISION" not in said and f"note: '{SHARED}' has LAMP_MOTH too." in said
    _patch(game, SHARED, "BattleScene 31720 ELSE BBG_B321")
    battle_deploy.deploy_battle(toml, backups_dir=root / "b1", **kw)
    said = _said(capsys)
    assert "ID COLLISION" in said and "LAMP_MOTH too" not in said


# ---------------------------------------------------------------- the zip for players
def test_the_numbers_are_read_out_of_the_built_scripts(moth, scripts):
    scripts()
    pool = '\n[encounter]\nscene = 31720\nscenes = [31720, 31722, 5, 31723]\nfreq = 60\n'
    steps = '\n[[cutscene]]\nsteps = [{ battle = 31724 }]\n'
    p = _room(moth.parent, pool + steps, fid=7000, name="ELSE", folder="ELSE")
    build.build_mod([build.FieldProject.load(p)], moth.parent / "dist", mod_name="M")
    eb = ModLayout(moth.parent / "dist").eb_path("us", "EVT_ELSE.eb.bytes").read_bytes()
    assert eventscan.scan_battle_numbers(eb) == [5, 31720, 31722, 31723, 31724]
    assert battles_missing(moth.parent / "dist") == {n: ["ELSE"] for n in (31720, 31722, 31723, 31724)}


def test_pack_says_which_battle_the_players_would_not_have(moth, scripts, capsys):
    scripts()
    dist = moth / "dist"
    campaign.build_campaign(moth / "campaign.toml")
    assert pack.unfinished_mod_warnings(dist) == []
    _say(moth)
    campaign.build_campaign(moth / "campaign.toml")
    (said,) = pack.unfinished_mod_warnings(dist)
    assert said.startswith("LAMP_1 starts battle 31720, which neither this mod nor the original game has. It would break off")
    assert "[[battle]] row in the campaign.toml" in said

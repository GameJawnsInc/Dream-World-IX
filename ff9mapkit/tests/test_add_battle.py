"""Giving a campaign a battle, making its files again from the game, and taking it out: campaignbattles.py,
``ff9mapkit add-battle`` and ``fetch-assets``.

The game is made up: each of its maps and battles says in its files which one it is."""
from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from ff9mapkit import campaign, campaignbattles, cli, journey
from ff9mapkit.battle import cardart, extract
from ff9mapkit.battle.build import BattleProject, validate_battle
from ff9mapkit.campaign import CampaignError
from ff9mapkit.config import LANGS, ModLayout

from ._playthrough import stand_in
from .test_battle import _groups
from .test_campaign_battles import FIGHT, _battle, _build, _lamp, _lint, _plan, _say

DONOR, ITS_MAP = "EF_R007", "BBG_B013"


@pytest.fixture(autouse=True)
def the_game(monkeypatch):
    """What was read out of the game: ``.maps`` and ``.scenes``."""
    class Read:
        maps, scenes = [], []

    def read_map(bbg, game=None, env=None):
        Read.maps.append(bbg)
        return _groups(), None, bbg

    def pictures(_env, bbg, out, names):
        for n in names:
            (Path(out) / f"{n}.png").write_bytes(f"{n} of {bbg}".encode())
        return list(names)

    def read_scene(donor, game=None):
        Read.scenes.append(donor)
        return {"raw16": f"{donor} raw16".encode(), "raw17": f"{donor} raw17".encode(), "donor_id": cardart.scene_id(donor),
                "eb": {x: f"{donor} {x}".encode() for x in LANGS}, "mes": {x: f"{donor} {x}".encode() for x in LANGS}}
    Read.maps, Read.scenes = [], []
    monkeypatch.setattr(extract, "read_bbg", read_map)
    monkeypatch.setattr(extract, "_save_textures", pictures)
    monkeypatch.setattr(extract, "read_scene_assets", read_scene)
    monkeypatch.setattr(cli, "_has_unitypy", lambda: True)
    monkeypatch.setattr("ff9mapkit.health.find_game", lambda *a, **k: (None, "none here"))
    stand_in(monkeypatch)
    return Read


@pytest.fixture
def lamp(tmp_path):
    """A campaign of two rooms and no battle, with what its author wrote about it."""
    cdir = _lamp(tmp_path, extra="")
    toml = cdir / "campaign.toml"
    toml.write_text(toml.read_text(encoding="utf-8").replace("[campaign]", "# My lamp story.\n[campaign]", 1)
                    + "\n# to do: a boss for LAMP_1\n", encoding="utf-8", newline="\n")
    return cdir


def _files(folder) -> dict:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def _run(capsys, *argv) -> tuple:
    rc = cli.main([str(a) for a in argv])
    said = capsys.readouterr()
    return rc, said.out, said.err


def _fork(cdir, name="MOTH", **kw):
    return campaignbattles.make(_plan(cdir), cdir, DONOR, name, **kw)


def _wipe(folder) -> None:
    """What a fresh clone of the repository has of a battle: what its author wrote."""
    for p in [p for p in folder.rglob("*") if p.is_file() and p.name != "battle.toml"]:
        p.unlink()


# ---------------------------------------------------------------- a copy of one of the game's
def test_a_campaign_gets_a_copy_of_one_of_the_games_battles(lamp, capsys):
    rc, out, err = _run(capsys, "add-battle", lamp / "campaign.toml", "--fork-scene", DONOR, "--name", "MOTH")
    assert (rc, err) == (0, "") and "added MOTH, battle 6050" in out and "No room starts it yet" in out
    bm = tomllib.loads((lamp / "MOTH/battle.toml").read_text(encoding="utf-8"))["battlemap"]
    assert (bm["scene_id"], bm["scene_name"], bm["source_scene"], bm["source_map"]) == (6050, "MOTH", DONOR, ITS_MAP)
    assert bm["bbg"] != ITS_MAP and f"a copy of {ITS_MAP} called {bm['bbg']}" in out and bm["fbx"] == f"{bm['bbg']}.fbx"
    text = (lamp / "campaign.toml").read_text(encoding="utf-8")
    assert "# My lamp story." in text and "# to do: a boss for LAMP_1" in text and "format = 2" in text
    assert [b.toml_rel for b in _plan(lamp).battles] == ["MOTH/battle.toml"] and _lint(lamp)[0] == []
    _build(lamp)
    assert f"BattleScene 6050 MOTH {bm['bbg']}" in (lamp / "dist/DictionaryPatch.txt").read_text(encoding="utf-8")
    assert not [p for p in lamp.iterdir() if p.name.startswith(".")]             # no half-made folder is left


def test_the_second_battle_has_numbers_of_its_own(lamp):
    a, b = _fork(lamp), _fork(lamp, "RAY")
    assert (a.number, b.number) == (6050, 6051) and a.project.bbg != b.project.bbg
    assert [x.toml_rel for x in _plan(lamp).battles] == ["MOTH/battle.toml", "RAY/battle.toml"] and _lint(lamp)[0] == []
    text = (lamp / "campaign.toml").read_text(encoding="utf-8")
    assert text.count(campaign._BATTLES_SAY) == 1 and text.count("[[battle]]") == 2


def test_its_numbers_can_be_chosen(lamp, capsys):
    rc, _out, _err = _run(capsys, "add-battle", lamp / "campaign.toml", "--fork-scene", "67", "--name", "MOTH", "--id", 6090,
                          "--map", "BBG_B021", "--ship-as", "BBG_B400")
    bm = _plan(lamp) and BattleProject.load(lamp / "MOTH/battle.toml").bm
    assert rc == 0 and (bm["scene_id"], bm["bbg"], bm["source_map"], bm["source_scene"]) == (6090, "BBG_B400", "BBG_B021", DONOR)


@pytest.mark.parametrize("change, says", [
    ({"donor": "EF_R999"}, "EF_R999 is not one of the game's battles"),
    ({"name": "EF_R007"}, "is one of the game's own battles"),
    ({"name": "THE MOTH"}, "letters, digits and underscores only"),
    ({"name": "LAMP"}, "is there already"),                              # a room's folder
    ({"number": 6001}, "room LAMP_1 have the same number"),
    ({"number": 3000}, "out of the custom band"),
    ({"bbg": "BBG_B900"}, "not one of the game's battle maps"),
])
def test_what_can_not_be_made_changes_nothing(lamp, change, says):
    (lamp / "LAMP").mkdir(exist_ok=True)
    before, asked = _files(lamp), {"donor": DONOR, "name": "MOTH", **change}
    with pytest.raises(CampaignError, match=says):
        campaignbattles.make(_plan(lamp), lamp, asked.pop("donor"), asked.pop("name"), **asked)
    assert _files(lamp) == before and not _plan(lamp).battles


def test_a_game_that_can_not_be_read_changes_nothing(lamp, monkeypatch, capsys):
    def lost(*_a, **_k):
        raise RuntimeError("FF9 install not found")
    monkeypatch.setattr(extract, "read_scene_assets", lost)                      # the map was read by then
    before = _files(lamp)
    rc, out, err = _run(capsys, "add-battle", lamp / "campaign.toml", "--fork-scene", DONOR, "--name", "MOTH")
    assert (rc, out, err.strip()) == (2, "", "FF9 install not found") and _files(lamp) == before
    assert not [p for p in lamp.iterdir() if p.name.startswith(".")]


@pytest.mark.parametrize("argv, says", [
    ([], "Say what to add"), (["B/battle.toml", "--fork-scene", DONOR], "Say what to add"),
    (["--fork-scene", DONOR], "--fork-scene also needs --name"), (["B/battle.toml", "--name", "X"], "--name goes with"),
    (["--fork-scene", DONOR, "--name", "X", "--files", "out"], "--files goes with"),
])
def test_the_command_says_what_is_missing(lamp, capsys, argv, says):
    rc, _out, err = _run(capsys, "add-battle", lamp / "campaign.toml", *argv)
    assert rc == 2 and says in err and not _plan(lamp).battles


# ---------------------------------------------------------------- numbers that nobody else has
def test_a_battle_steps_over_what_others_have(lamp, tmp_path):
    other = _lamp(tmp_path, folder="rain", first=6050, extra="")                 # rooms 6050 and 6051
    _battle(other / "SQUALL", number=6052, name="SQUALL")
    _say(other, "SQUALL/battle.toml")
    mod = tmp_path / "game" / "FF9CustomMap"
    mod.mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text("BattleScene 6053 OLD BBG_B400\nFieldScene 6054 11 A A 6054\n", encoding="utf-8")
    assert campaignbattles.free_number(_plan(lamp), lamp) == 6053
    assert campaignbattles.free_number(_plan(lamp), lamp, game=tmp_path / "game") == 6055


def test_a_full_block_gives_the_number_after_the_last_room(lamp):
    plan = _plan(lamp)
    plan.rows[-1].new_id = 6120
    plan.members += [campaign.Member(0, i, f"R{i}", "editable", 11, "", f"R{i}/r.field.toml", False) for i in range(6050, 6100)]
    assert campaignbattles.free_number(plan, lamp) == 6121


def test_no_room_gets_the_number_of_a_battle(lamp, monkeypatch):
    _battle(lamp / "MOTH", number=6002)
    _battle(lamp / "RAY", number=6004, name="RAY", bbg="BBG_B321")                # in the folder, not listed
    _say(lamp, "MOTH/battle.toml")
    plan = _plan(lamp)
    monkeypatch.setattr("ff9mapkit.pack.new_project", lambda *a, **k: None)
    assert [campaign.add_field(plan, lamp, name=n).new_id for n in ("A", "B")] == [6003, 6005]


def test_a_new_campaign_and_a_new_hub_step_over_battles_too(tmp_path):
    cdir = _lamp(tmp_path, extra="")
    base = campaign.free_id_base("Cave", tmp_path / "cave")[0]
    hub = journey.free_hub_id("World Hub", tmp_path)
    _battle(cdir / "MOTH", number=base + 70)
    _battle(cdir / "RAY", number=hub, name="RAY", bbg="BBG_B321")
    _say(cdir, "MOTH/battle.toml", "RAY/battle.toml")
    assert campaign.free_id_base("Cave", tmp_path / "cave")[0] != base and journey.free_hub_id("World Hub", tmp_path) != hub


def test_a_second_fork_of_a_zone_steps_over_battles(tmp_path):
    class Walk:
        nodes = {i: {"found": True} for i in (300, 301, 302)}
    _ids, new_id, _names = campaign.assign_ids(Walk, id_base=6000, prior={300: (6000, "A")}, reserved_ids={6000}, avoid={6001})
    assert new_id == {300: 6000, 301: 6002, 302: 6003}


def test_two_campaigns_begin_at_different_maps(lamp, tmp_path):
    plan, free = _plan(lamp), campaignbattles.free_map
    first = free(plan, lamp, "MOTH")
    assert first == free(plan, lamp, "MOTH") != free(plan, lamp, "RAY") and 178 <= int(first[5:]) <= 999
    _battle(lamp / "MOTH", bbg=first)
    second = free(plan, lamp, "MOTH")
    ModLayout(tmp_path / "game" / "SomeMod").battlemap_dir(second).mkdir(parents=True)
    assert len({first, second, free(plan, lamp, "MOTH", game=tmp_path / "game")}) == 3


# ---------------------------------------------------------------- one that is made already
def test_a_battle_in_the_campaigns_folder_is_listed_where_it_is(lamp, capsys):
    _battle(lamp / "MOTH")
    room = lamp / _plan(lamp).members[1].toml_rel
    room.write_text(room.read_text(encoding="utf-8") + FIGHT.format(31720), encoding="utf-8")
    rc, out, err = _run(capsys, "add-battle", lamp / "campaign.toml", lamp / "MOTH")
    assert (rc, err) == (0, "") and "added LAMP_MOTH, battle 31720" in out and "Started by LAMP_1." in out
    assert "Still to do" not in out and [b.toml_rel for b in _plan(lamp).battles] == ["MOTH/battle.toml"]
    assert _lint(lamp)[0] == []


def test_its_files_can_be_in_another_folder(lamp, capsys):
    _battle(lamp / "MOTH", files=lamp / "out/moth")
    rc, out, _err = _run(capsys, "add-battle", lamp / "campaign.toml", lamp / "MOTH/battle.toml", "--files", lamp / "out/moth")
    (b,) = _plan(lamp).battles
    assert rc == 0 and (b.toml_rel, b.files) == ("MOTH/battle.toml", "out/moth") and "Still to do" not in out
    assert campaign._FILES_SAY in (lamp / "campaign.toml").read_text(encoding="utf-8")


def test_a_battle_from_elsewhere_is_copied_in(lamp, tmp_path):
    src = _battle(tmp_path / "project", bbg="BBG_B400")
    b = campaignbattles.add(_plan(lamp), lamp, src)
    assert b.row.toml_rel == "LAMP_MOTH/battle.toml" and _files(lamp / "LAMP_MOTH") == _files(tmp_path / "project")
    assert _lint(lamp)[0] == [] and src.is_file()


def test_what_is_still_to_do_is_said(lamp, capsys):
    toml = _battle(lamp / "MOTH", more='\n[scene]\ncamera_zoom = 0\n')
    _wipe(lamp / "MOTH")
    rc, out, _err = _run(capsys, "add-battle", lamp / "campaign.toml", toml)
    assert rc == 0 and "Still to do: the build needs files that are not there: BBG_B320.fbx" in out


@pytest.mark.parametrize("how, says", [
    ("twice", "lists MOTH/battle.toml already"), ("a room's number", "room LAMP_1 have the same number"),
    ("another's name", "both say scene_name"), ("more", r"has more in it than this battle \(inn/inn.field.toml\)"),
    ("around", "The campaign is inside of"), ("there", "is there already"), ("none", "there is no such file"),
    ("no battle", "it has no \\[battlemap\\] table"), ("files outside", "should both be in the campaign's folder"),
    ("name", "invalid member name"),
])
def test_what_can_not_be_added_changes_nothing(lamp, tmp_path, how, says):
    toml, files = _battle(tmp_path / "project", bbg="BBG_B400"), None
    if how in ("twice", "another's name"):
        _battle(lamp / "MOTH")
        _say(lamp, "MOTH/battle.toml")
        toml = lamp / "MOTH/battle.toml" if how == "twice" else toml
    elif how == "a room's number":
        toml = _battle(tmp_path / "project", number=6001)
    elif how == "more":
        (toml.parent / "inn").mkdir()
        (toml.parent / "inn/inn.field.toml").write_text("[field]\nid = 7000\n", encoding="utf-8")
    elif how == "around":
        toml = _battle(tmp_path)
    elif how == "there":
        (lamp / "LAMP_MOTH").mkdir()
    elif how == "none":
        toml = tmp_path / "nothing"
    elif how == "no battle":
        toml.write_text("[scene]\n", encoding="utf-8")
    elif how == "files outside":
        files = tmp_path
    elif how == "name":
        toml = _battle(tmp_path / "project", name="../MOTH")
    before = _files(lamp)
    with pytest.raises(CampaignError, match=says):
        campaignbattles.add(_plan(lamp), lamp, toml, files=files)
    assert _files(lamp) == before


# ---------------------------------------------------------------- its files, on another computer
def test_a_fresh_clone_gets_its_battles_files_from_the_game(lamp, the_game, capsys):
    b = _fork(lamp)
    b.path.write_text(b.path.read_text(encoding="utf-8") + "\n# mine\n", encoding="utf-8")
    whole = _files(lamp / "MOTH")
    assert _run(capsys, "fetch-assets", lamp / "campaign.toml")[1].startswith("nothing to fetch")
    _wipe(lamp / "MOTH")
    assert "Run `ff9mapkit fetch-assets <campaign.toml>` to make them from your own install." in _lint(lamp)[1][0]
    with pytest.raises(CampaignError, match="fetch-assets"):
        _build(lamp)
    rc, out, err = _run(capsys, "fetch-assets", lamp / "campaign.toml")
    assert (rc, err) == (0, "") and f"battle MOTH/battle.toml: made {len(whole) - 1} file(s)" in out
    assert "Its map is the game's own again" in out and _files(lamp / "MOTH") == whole and _build(lamp)
    assert json.loads(whole["scene/donor.json"]) == {"donor": DONOR, "donor_id": 67, "src_bbg": ITS_MAP}
    assert (the_game.maps, the_game.scenes) == ([ITS_MAP] * 2, [DONOR] * 2)


def test_a_map_that_was_changed_stays(lamp, the_game, capsys):
    b = _fork(lamp)
    b.project.path(b.project.fbx_rel).write_text("; my own shape\n", encoding="ascii")
    (lamp / "MOTH/image0.png").write_bytes(b"my own paint")
    (lamp / "MOTH/scene/btlseq.raw17.bytes").unlink()
    the_game.maps.clear()
    rc, out, _err = _run(capsys, "fetch-assets", lamp / "MOTH/battle.toml")
    assert rc == 0 and "made 1 file(s)" in out and "Its map" not in out and the_game.maps == []
    assert (lamp / "MOTH/image0.png").read_bytes() == b"my own paint"
    assert _run(capsys, "fetch-assets", lamp / "MOTH/battle.toml", "--force")[0] == 0
    assert (lamp / "MOTH/image0.png").read_bytes() == f"image0 of {ITS_MAP}".encode()


def test_a_map_of_ones_own_is_not_made_again(lamp, the_game, capsys):
    b = _fork(lamp)
    text = b.path.read_text(encoding="utf-8")
    b.path.write_text(text.replace(f'source_map = "{ITS_MAP}"\n', ""), encoding="utf-8")
    _wipe(lamp / "MOTH")
    the_game.maps.clear()
    assert "the map is yours to make" in _lint(lamp)[1][0]
    rc, out, err = _run(capsys, "fetch-assets", lamp / "campaign.toml")
    assert rc == 2 and "battle MOTH/battle.toml: made" in out and "A map that you made or changed is yours to put back" in err
    assert the_game.maps == [] and (lamp / "MOTH/scene/us.eb.bytes").is_file() is False
    assert (lamp / "MOTH/scene/eb/us.eb.bytes").read_bytes() == b"EF_R007 us"
    assert _run(capsys, "fetch-assets", lamp / "campaign.toml", "--force")[0] == 2 and the_game.maps == []


def test_a_battle_from_before_the_key_names_its_scene_in_its_comment(lamp, capsys):
    _battle(lamp / "MOTH")
    toml = lamp / "MOTH/battle.toml"
    _wipe(lamp / "MOTH")
    _say(lamp, "MOTH/battle.toml")
    rc, _out, err = _run(capsys, "fetch-assets", toml)
    assert rc == 2 and 'source_map = "BBG_B013"' in err and 'source_scene = "EF_R007"' in err
    toml.write_text("# MINTED battle: donor scene FR_R005 (id 9).\n" + toml.read_text(encoding="utf-8"), encoding="utf-8")
    rc, _out, err = _run(capsys, "fetch-assets", toml)
    assert rc == 2 and "source_scene" not in err and (lamp / "MOTH/scene/mes/us.mes").read_bytes() == b"FR_R005 us"


def test_files_kept_elsewhere_are_made_there(lamp, capsys):
    b = _fork(lamp)
    files = {k: v for k, v in _files(lamp / "MOTH").items() if k != "battle.toml"}
    _wipe(lamp / "MOTH")
    _say(lamp, campaign.Battle("MOTH/battle.toml", "out/moth"))
    assert _run(capsys, "fetch-assets", b.path)[0] == 0
    assert _files(lamp / "out/moth") == files and [p.name for p in (lamp / "MOTH").rglob("*") if p.is_file()] == ["battle.toml"]


@pytest.mark.parametrize("key, value, says", [
    ("source_scene", "EF_R999", "not one of the game's battles"), ("source_map", "BBG_B900", "not one of the game's battle maps"),
    ("source_map", "013", "not one of the game's battle maps"),
])
def test_a_wrong_source_is_said_by_the_check(tmp_path, key, value, says):
    project = BattleProject.load(_battle(tmp_path / "MOTH", more=f'{key} = "{value}"\n'))
    assert [p for p in validate_battle(project) if says in p]


def test_the_importer_says_what_it_made_a_battle_from(tmp_path):
    _meta, toml = extract.write_battle_project(ITS_MAP, tmp_path / "a", name="A", scene_id=31000, fork_scene=DONOR)
    assert BattleProject.load(toml).bm == {"bbg": ITS_MAP, "fbx": f"{ITS_MAP}.fbx", "scene_id": 31000, "scene_name": "A",
                                           "source_map": ITS_MAP, "source_scene": DONOR}
    _meta, toml = extract.write_battle_project(ITS_MAP, tmp_path / "b")
    assert BattleProject.load(toml).bm == {"bbg": ITS_MAP, "fbx": f"{ITS_MAP}.fbx", "source_map": ITS_MAP}
    assert validate_battle(BattleProject.load(toml)) == []


# ---------------------------------------------------------------- one that goes
def test_a_battle_is_taken_out_and_its_files_stay(lamp):
    _fork(lamp)
    _fork(lamp, "RAY")
    change = campaignbattles.take_out(lamp / "campaign.toml", "MOTH/battle.toml")
    assert change.says == ["Its files stay in MOTH/.", "The next deploy of the campaign takes it out of the game too."]
    change.apply()
    assert [b.toml_rel for b in _plan(lamp).battles] == ["RAY/battle.toml"] and (lamp / "MOTH/battle.toml").is_file()
    left = (lamp / "campaign.toml").read_text(encoding="utf-8")
    assert campaign._BATTLES_SAY in left and "# My lamp story." in left
    campaignbattles.take_out(lamp / "campaign.toml", "RAY/battle.toml").apply()
    last = (lamp / "campaign.toml").read_text(encoding="utf-8")
    assert "battle" not in last and "# to do: a boss for LAMP_1" in last and not _plan(lamp).battles


def test_the_rooms_that_still_start_it_are_named(tmp_path):
    cdir = _lamp(tmp_path, "MOTH/battle.toml")
    _battle(cdir / "MOTH")
    says = campaignbattles.take_out(cdir / "campaign.toml", "MOTH/battle.toml").says
    assert says[-1].startswith("LAMP_1 still starts it, and a battle that nothing in the game has breaks off")
    with pytest.raises(CampaignError, match="lists no battle RAY"):
        campaignbattles.take_out(cdir / "campaign.toml", "RAY/battle.toml")


def test_adding_and_taking_out_gives_the_file_back(lamp):
    toml = lamp / "campaign.toml"
    campaignbattles.add(_plan(lamp), lamp, _battle(lamp / "RAY", number=6070, name="RAY"))
    before = toml.read_text(encoding="utf-8")
    _fork(lamp)
    campaignbattles.take_out(toml, "MOTH/battle.toml").apply()
    assert toml.read_text(encoding="utf-8") == before

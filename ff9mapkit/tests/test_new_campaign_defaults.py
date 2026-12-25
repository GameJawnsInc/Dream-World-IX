"""What a new campaign is given when its author names neither ids, folder nor rooms: values no other campaign uses.

They were fixed -- field id 4000, ``FF9CustomMap``, ``ROOM1`` -- so two campaigns made with the defaults claimed the
same ids, replaced each other's mod folder, and ran one script for both first rooms.
"""

from __future__ import annotations

import json
import tomllib

import pytest

from ff9mapkit import campaign, cli, health, journey, pack, stamp


# --------------------------------------------------------------------------- a free block of ids
def test_suggest_free_base_takes_the_first_block_with_nothing_in_it():
    assert pack.suggest_free_base(5000) == 5000
    assert pack.suggest_free_base(5000, {5099}) == 5100, "one id at the block's end is enough to pass it over"
    assert pack.suggest_free_base(5000, {5000, 5150}) == 5200
    assert pack.suggest_free_base(4000) == 4100, "4003 is the shared test slot"
    assert pack.suggest_free_base(4000, avoid=()) == 4000


def test_suggest_free_base_misses_the_world_hole_and_stays_in_its_band():
    assert pack.suggest_free_base(9000) == 9100
    assert pack.suggest_free_base(9800, {9800}) == 4100, "past the top it looks below the start"
    assert pack.suggest_free_base(30100, {30100}) == 30200, "a pin in the scratch band stays in the scratch band"
    assert pack.suggest_free_base(32700) == 30000, "32700-32799 runs past the last id the engine can hold"
    with pytest.raises(ValueError, match="type a first field id"):
        pack.suggest_free_base(5000, range(4000, 9900))


# --------------------------------------------------------------------------- beside other campaigns
def _camp(root, name, **kw):
    folder = root / name.lower().replace(" ", "_")
    return campaign.new_campaign(name, kw.pop("mod_folder", "FF9CustomMap"), folder, **kw), folder


def test_a_campaigns_ids_miss_the_ones_beside_it(tmp_path):
    usual, why = campaign.free_id_base("Cave", tmp_path / "cave")
    assert (usual, why) == (pack.suggest_free_base(pack.suggest_base("Cave")), "")
    _camp(tmp_path, "Village", id_base=usual)                     # EMPTY: it has claimed the block all the same
    base, why = campaign.free_id_base("Cave", tmp_path / "cave")
    assert base == pack.suggest_free_base(usual, {usual}) != usual and why == ""


def test_a_pinned_first_id_is_kept_while_it_is_free(tmp_path):
    assert campaign.free_id_base("Cave", tmp_path / "cave", pinned=4000) == (4000, "")
    _camp(tmp_path, "Village", id_base=4000)
    base, why = campaign.free_id_base("Cave", tmp_path / "cave", pinned=4000)
    assert base == 4100 and "4100" in why and "4000" in why


def test_a_campaigns_ids_miss_what_the_install_registers(tmp_path):
    mod = tmp_path / "game" / "SomeMod"
    mod.mkdir(parents=True)
    (mod / "DictionaryPatch.txt").write_text("FieldScene 5010 11 FBG_N11_X A 5010\n", encoding="utf-8")
    assert campaign.free_id_base("Cave", tmp_path / "cave", pinned=5000, game=tmp_path / "game")[0] == 5100


def test_only_another_campaign_takes_the_usual_folder(tmp_path):
    here = tmp_path / "cave"
    assert campaign.free_mod_folder("Cave of Winds", here) == ("FF9CustomMap", "")
    _camp(tmp_path, "Village")
    folder, why = campaign.free_mod_folder("Cave of Winds", here)
    assert folder == "FF9CustomMap-cave_of_winds" and "'village'" in why and folder in why
    _camp(tmp_path, "Old Cave", mod_folder="ff9custommap-CAVE_OF_WINDS")          # Windows: the same folder
    assert campaign.free_mod_folder("Cave of Winds", here)[0] == "FF9CustomMap-cave_of_winds2"
    assert campaign.free_mod_folder("Cave of Winds", here, pinned="FF9CustomMap-mine") == ("FF9CustomMap-mine", "")


def test_the_installs_folder_says_which_campaign_is_in_it(tmp_path):
    game, here = tmp_path / "game", tmp_path / "cave"
    live = game / "FF9CustomMap"
    live.mkdir(parents=True)
    (live / "DictionaryPatch.txt").write_text("FieldScene 5010 11 FBG_N11_X A 5010\n", encoding="utf-8")
    # rooms deployed one by one: the first campaign is made FROM them and replaces them
    assert campaign.free_mod_folder("Cave", here, game=game) == ("FF9CustomMap", "")

    def deployed_from(source):
        (live / stamp.STAMP_NAME).write_text(json.dumps({"members": [], "source": str(source)}), encoding="utf-8")
    deployed_from(tmp_path / "elsewhere" / "village" / "campaign.toml")
    folder, why = campaign.free_mod_folder("Cave", here, game=game)
    assert folder == "FF9CustomMap-cave" and "'village'" in why
    deployed_from(here / "campaign.toml")
    assert campaign.free_mod_folder("Cave", here, game=game) == ("FF9CustomMap", ""), "its own last deploy"
    deployed_from(tmp_path / "room" / "room.field.toml")
    assert campaign.free_mod_folder("Cave", here, game=game) == ("FF9CustomMap", ""), "one room is not a campaign"


# --------------------------------------------------------------------------- room names
@pytest.mark.parametrize("name, tag", [
    ("Cave", "CAVE"), ("The Sunken Cathedral", "SUNKEN"), ("My Campaign", "CAMPAIGN"), ("Dante's Fort", "DANTE"),
    ("7th Heaven", "7TH"), ("The", "THE"), ("", "CAMP"), ("\u6d1e\u7a9f", "CAMP"), ("Observatorium-Tower", "OBSERVATORIU"),
])
def test_a_campaigns_room_tag(name, tag):
    assert campaign.room_tag(name) == tag


def test_the_suggested_room_name_is_this_campaigns_own(tmp_path):
    plan, here = _camp(tmp_path, "Cave of Winds", id_base=4100)
    assert campaign.suggest_room_name(plan, here) == "CAVE_ROOM1"
    campaign.add_field(plan, here, name="CAVE_ROOM1")
    assert campaign.suggest_room_name(plan, here) == "CAVE_ROOM2"
    other, there = _camp(tmp_path, "Cave Two", id_base=4200)
    assert campaign.suggest_room_name(other, there) == "CAVE_TWO_ROOM1", "CAVE_ is Cave of Winds' tag"
    assert campaign.suggest_room_name(plan, here) == "CAVE_ROOM2", "... which keeps the one its rooms carry"


# --------------------------------------------------------------------------- the command, twice, then joined
def test_two_campaigns_made_with_the_defaults_can_be_in_one_journey(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_deploy_cfg", lambda: {})                    # never the checkout's own pins
    monkeypatch.setattr(health, "find_game", lambda *_a: (None, ""))           # ... nor a real install
    made = {}
    for name in ("Village", "Cave"):
        folder = tmp_path / name.lower()
        assert cli.main(["new-campaign", str(folder), "--name", name]) == 0
        room = capsys.readouterr().out.strip().splitlines()[-1].rpartition("--name ")[2]
        assert cli.main(["add-field", str(folder / "campaign.toml"), "--name", room]) == 0
        capsys.readouterr()
        made[name] = tomllib.loads((folder / "campaign.toml").read_text(encoding="utf-8"))
    v, c = made["Village"], made["Cave"]
    assert v["campaign"]["mod_folder"] == "FF9CustomMap" and c["campaign"]["mod_folder"] == "FF9CustomMap-cave"
    assert (v["field"][0]["name"], c["field"][0]["name"]) == ("VILLAGE_ROOM1", "CAVE_ROOM1")
    (tmp_path / "journeys.toml").write_text(
        '[hub]\nname = "HUB"\nid = 30000\n\n'
        '[[journey]]\nid = "a"\ncampaigns = ["village"]\nentry = { campaign = "village", field = "VILLAGE_ROOM1" }\n'
        '[[journey]]\nid = "b"\ncampaigns = ["cave"]\nentry = { campaign = "cave", field = "CAVE_ROOM1" }\n',
        encoding="utf-8")
    man = journey.load_journeys(tmp_path / "journeys.toml")
    assert journey.lint_manifest(man)[0] == []
    assert journey.build_deploy_plan(man).folder_conflicts == []


def test_what_the_author_names_is_used_as_it_is(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_deploy_cfg", lambda: {})
    monkeypatch.setattr(health, "find_game", lambda *_a: (None, ""))
    _camp(tmp_path, "Village", id_base=4000)
    assert cli.main(["new-campaign", str(tmp_path / "cave"), "--name", "Cave", "--id-base", "4000",
                     "--mod-folder", "FF9CustomMap"]) == 0
    out = capsys.readouterr().out
    assert "id_base 4000, mod_folder FF9CustomMap)" in out and "of its own" not in out

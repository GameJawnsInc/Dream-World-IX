"""The same room in two mod folders (ff9mapkit.deploystack.same_rooms), and what a journey's deploy does with the folders.

A zone's rooms go one by one into the folder that everybody shares. When the zone becomes a story of a hub, the journey's
deploy puts the same rooms into a folder of its own. The game takes the copy that stands higher in its list, so nothing is
torn; but the deploy stopped at every one of them as a collision, and its advice was to take the shared folder out of the
list, with everybody's work and the battles in it. Later it went in, and left it to the player to put its folders above the
shared one. It does that itself now (test_modlist.py has the list's own tests).

The installs are real ones into a made-up game folder; only the scripts are stood in for."""
from __future__ import annotations

import shutil

import pytest

from ff9mapkit import deploy, deployfield, newgame, rearrange, stamp
from ff9mapkit.deploystack import (check_id_collisions, check_name_collisions, dictionary_ids_at, eb_names_at, same_rooms,
                                   same_rooms_hide_us, same_rooms_note)

from .test_home_hub import _room
from .test_hub_room_deploy import HUB, SHARED, _files, _listed, _load, _project
from .test_journey_doors import _game
from .test_newgame import _opening
from .test_startcard import HUB_ID, ROWS

AERIE, VILLAGE = "FF9CustomMap-aerie", "FF9CustomMap-village"
ROOMS = [(6000, "aerie", "LIFT"), (6001, "aerie", "YARD"), (6100, "village", "GATE")]


# ---------------------------------------------------------------- the rule
def _patch(game, folder, *lines):
    (game / folder).mkdir(parents=True, exist_ok=True)
    (game / folder / "DictionaryPatch.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    d = game / folder / "StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/us"
    d.mkdir(parents=True, exist_ok=True)
    for ln in lines:
        if ln.startswith("FieldScene"):
            (d / f"EVT_{ln.split()[4]}.eb.bytes").write_bytes(b"\0")


def _line(fid, name):
    return f"FieldScene {fid} 11 {name} {name} {fid}"


def _same(game, target, *rooms, order):
    return same_rooms(game, target, {fid: ("FieldScene", name) for fid, name in rooms}, folder_names=order)


@pytest.mark.parametrize("order, relation, hidden", [
    (["Top", "Us", "Low"], "we_shadow", False), (["Low", "Us"], "shadows_us", True), (["Low"], "ambiguous", False),
    (["LOW", "us"], "shadows_us", True),                                     # one folder on Windows, however it is written
])
def test_a_room_in_two_folders_is_one_room(tmp_path, order, relation, hidden):
    _patch(tmp_path, order[-1] if relation == "we_shadow" else order[0], _line(6000, "LIFT"), _line(7000, "ELSE"))
    same = _same(tmp_path, "Us", (6000, "LIFT"), (6001, "YARD"), order=order)
    assert [(s.relation, s.rooms, s.others) for s in same] == [(relation, ((6000, "LIFT"),), 1)]
    assert same_rooms_hide_us(same) is hidden
    kw = {"folder_names": order, "same": same}
    assert check_id_collisions(tmp_path, "Us", [6000, 6001], **kw) == []
    assert check_name_collisions(tmp_path, "Us", {"EVT_LIFT", "EVT_YARD"}, {"FBG_N11_LIFT"}, **kw) == []


@pytest.mark.parametrize("theirs", [_line(6000, "ELSE"), _line(6005, "LIFT"), "BattleScene 6000 LIFT BBG_B001"])
def test_any_other_overlap_is_still_a_collision(tmp_path, theirs):
    """Another room on the id, another room with the name, a battle on the number."""
    _patch(tmp_path, "Low", theirs)
    order = ["Us", "Low"]
    same = _same(tmp_path, "Us", (6000, "LIFT"), order=order)
    ids = check_id_collisions(tmp_path, "Us", [6000], folder_names=order, same=same)
    names = check_name_collisions(tmp_path, "Us", {"EVT_LIFT"}, set(), folder_names=order, same=same)
    assert same == [] and len(ids) + len(names) == 1


def test_two_rooms_in_one_test_slot_are_two_rooms(tmp_path):
    """A test slot gives a room the slot's name, so the name says nothing there."""
    _patch(tmp_path, "Low", _line(4003, "TESTROOM"), _line(30500, "TEST30500"))
    assert _same(tmp_path, "Us", (4003, "TESTROOM"), (30500, "TEST30500"), order=["Us", "Low"]) == []


# ---------------------------------------------------------------- ...a room that has another name since then
@pytest.mark.parametrize("ours, theirs, recorded", [
    (("COURT", "YARD"), "YARD", None),                                       # renamed here
    (("COURT", "FIELD", "YARD"), "FIELD", None),                             # twice, and that folder is older still
    (("YARD",), "COURT", {"name": "COURT", "was": ["YARD"]}),                # renamed in another checkout, not here
    (("PLACE", "YARD"), "COURT", {"name": "COURT", "was": ["YARD"]}),        # in both, each its own way
])
def test_a_room_is_known_by_the_name_it_had(tmp_path, ours, theirs, recorded):
    _patch(tmp_path, "Low", _line(6000, "LIFT"), _line(6001, theirs))
    if recorded:
        stamp.write(tmp_path / "Low", {"members": [{"id": 6001, **recorded}]})
    same = same_rooms(tmp_path, "Us", {6000: ("FieldScene", "LIFT"), 6001: ("FieldScene", *ours)}, ["Us", "Low"])
    assert [(s.rooms, s.there, s.others) for s in same] == [(((6000, "LIFT"), (6001, ours[0])), ((6001, theirs),), 0)]
    assert f"'Low' has 2 of these rooms too (LIFT, {ours[0]} ({theirs} there))." in same_rooms_note(same, "Us")
    kw = {"folder_names": ["Us", "Low"], "same": same}
    assert check_id_collisions(tmp_path, "Us", [6000, 6001], **kw) == []
    # a new room took the old name: this room has that file in the other folder, and the new one has it in ours
    assert check_name_collisions(tmp_path, "Us", {f"EVT_{ours[0]}", f"EVT_{theirs}"}, set(), **kw) == []


@pytest.mark.parametrize("recorded", [None, {"id": 6001, "name": "HALL", "was": ["YARD"]},     # another room lies there now
                                      {"id": 6002, "name": "COURT", "was": ["YARD"]}])         # ...or the note is of another
def test_a_note_about_another_room_does_not_count(tmp_path, recorded):
    _patch(tmp_path, "Low", _line(6001, "COURT"))
    if recorded:
        stamp.write(tmp_path / "Low", {"members": [recorded]})
    assert _same(tmp_path, "Us", (6001, "YARD"), order=["Us", "Low"]) == []


def test_the_note_says_which_copy_shows_and_what_to_keep(tmp_path):
    rooms = [(6000 + k, n) for k, n in enumerate(("LIFT", "YARD", "HALL", "ROOF", "WELL"))]
    _patch(tmp_path, "Low", *(_line(*r) for r in rooms), _line(7000, "ELSE"), "BattleScene 7001 BOSS BBG_B001")

    def note(order, *some):
        return same_rooms_note(_same(tmp_path, "Us", *(some or rooms), order=order), "Us")

    assert note(["Us", "Low"]) == (
        "'Low' has 5 of these rooms too (LIFT, YARD, HALL and 2 more). The game uses the folder that stands higher in "
        "Memoria.ini, which is 'Us'. While it is in the list, a room that you deploy into 'Low' alone does not show.")
    assert note(["Low", "Us"]) == (
        "'Low' has 5 of these rooms too (LIFT, YARD, HALL and 2 more), and it stands above 'Us' in Memoria.ini: the game "
        "goes on showing its copies. Put 'Us' above 'Low', in FolderNames and in Priorities.")
    assert note(["Low"], rooms[0]) == (
        "'Low' has LIFT too. The game uses the folder that stands higher in Memoria.ini, so put 'Us' above it. Keep 'Low' "
        "in the list: it has 6 other fields or battles.")
    assert note(["Low"]).endswith("Keep 'Low' in the list: it has 2 other fields or battles.")
    _patch(tmp_path, "Low", _line(*rooms[0]))
    assert note(["Low"]).endswith("so put 'Us' above it. 'Low' has no other field or battle.")
    assert same_rooms_note([], "Us") is None


# ---------------------------------------------------------------- a journey over rooms that were deployed alone
def _alone(root, folder, fid, room, name, checkout="r", **kw):
    return deployfield.deploy_field_at_id(root / room / f"{name}.field.toml", field_id=fid, name=name, mod_folder=folder,
                                          game=root / "game", backups_dir=root / "b", reverts_dir=root / checkout, **kw)


@pytest.fixture
def zones(tmp_path, monkeypatch, capsys):
    """Two zones with three of their rooms deployed alone into the shared folder, and somebody else's room beside them."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    path = _project(tmp_path)
    _room(tmp_path, "", fid=7000, name="ELSE", folder="ELSE")
    _load(_game(tmp_path, monkeypatch), SHARED, "MoguriMain")
    for fid, zone, name in ROOMS:
        assert _alone(tmp_path, SHARED, fid, f"{zone}/{name}", name)["rc"] == 0
    assert _alone(tmp_path, SHARED, 7000, "ELSE", "ELSE")["rc"] == 0
    assert "COLLISION" not in capsys.readouterr().out
    return path


def _journey(path, single="", *, apply=True, **kw):
    root = path.parent
    shutil.rmtree(root / "b", ignore_errors=True)                            # a backup is named by the second
    return deploy.deploy_journey(path, game=root / "game", apply=apply, single_folder=single, backups_dir=root / "b",
                                 reverts_dir=root / "r", **kw)["rc"]


def _said(capsys) -> str:
    got = capsys.readouterr()
    return got.out + got.err


@pytest.mark.parametrize("single, folders, notes", [("", [HUB], 1), (None, [HUB, AERIE, VILLAGE], 2)])
def test_a_journey_goes_in_above_them(zones, capsys, single, folders, notes):
    game = zones.parent / "game"
    before = _files(game / SHARED)
    for apply in (False, True):
        assert _listed(game) == [SHARED, "MoguriMain"]
        assert _journey(zones, single, apply=apply) == 0
        said = _said(capsys)
        assert "COLLISION" not in said and "remove" not in said.lower().replace("removes", "")
        assert said.count(f"note: '{SHARED}' has ") == notes                 # once a folder, not again for each campaign
        assert f"While it is in the list, a room that you deploy into '{SHARED}' alone does not show." in said
        assert "at the top of the game's mod list" in said and "by hand" not in said
    assert _listed(game) == [*folders, SHARED, "MoguriMain"] and _files(game / SHARED) == before
    assert {i for f in folders for i in dictionary_ids_at(game / f)} == {HUB_ID, 6000, 6001, 6002, 6100, 6101}


@pytest.mark.parametrize("single", ["", None])
def test_it_moves_its_folders_above_the_old_copies(zones, capsys, single):
    """The game would go on showing those. Told to keep out of the list, the deploy has to stop there: it cannot do both."""
    game = zones.parent / "game"
    _load(game, SHARED, HUB, AERIE, VILLAGE)
    for apply in (False, True):
        assert _journey(zones, single, apply=apply, no_mod_list=True) == 2
        said = _said(capsys)
        ours = HUB if single == "" else AERIE
        assert f"Put '{ours}' above '{SHARED}', in FolderNames and in Priorities." in said
        assert "COLLISION" not in said and sorted(d.name for d in game.glob("FF9CustomMap*/")) == [SHARED]
    if single == "":
        assert _journey(zones, single, allow_collision=True, no_mod_list=True) == 0
        assert f'FolderNames = "{HUB}", "{SHARED}", "{AERIE}", "{VILLAGE}"\n' in _said(capsys)      # the step by hand
    assert _listed(game) == [SHARED, HUB, AERIE, VILLAGE]
    assert _journey(zones, single) == 0
    assert f"{HUB} {'(it was number 2)' if single is None else 'is at the top of'}" in _said(capsys)
    assert _listed(game) == [HUB, SHARED, AERIE, VILLAGE] if single == "" else [HUB, AERIE, VILLAGE, SHARED]


@pytest.mark.parametrize("single, folder", [("", HUB), (None, AERIE)])
def test_a_room_that_was_renamed_since_then(zones, capsys, single, folder):
    """The shared folder has it under the old name. That stopped the journey's deploy, and the advice was to give the
    campaign other ids: every save would have lost its place."""
    root, campaign = zones.parent, zones.parent / "aerie/campaign.toml"
    game, shared = root / "game", _files(root / "game" / SHARED)
    rearrange.rename_room(campaign, "YARD", "COURT").apply()
    for apply in (False, True):
        assert _journey(zones, single, apply=apply) == 0
        said = _said(capsys)
        assert "COLLISION" not in said and "COURT (YARD there)" in said
    assert dictionary_ids_at(game / folder)[6001] == ("FieldScene", "COURT") and _files(game / SHARED) == shared
    assert {"EVT_COURT"} <= eb_names_at(game / folder) and "EVT_YARD" not in eb_names_at(game / folder)

    # the same by hand, without a word about the old name: nobody can know that, but the refusal says what to do
    plain = "".join(ln for ln in campaign.read_text(encoding="utf-8").splitlines(True) if not ln.startswith("was = "))
    campaign.write_text(plain, encoding="utf-8")
    for apply in (False, True):
        assert _journey(zones, single, apply=apply) == 2
        said = _said(capsys)
        assert ('But if COURT is the room that was called YARD, keep its id and write the old name into its row in campaign.toml: '
                'was = ["YARD"].') in said
    campaign.write_text(plain.replace('name = "COURT"\n', 'name = "COURT"\nwas = "YARD"\n'), encoding="utf-8")
    assert _journey(zones, single) == 0                                      # what it says to do (and without the brackets)


def test_a_campaign_whose_room_was_renamed_since_then(zones, capsys):
    root, campaign = zones.parent, zones.parent / "aerie/campaign.toml"
    kw = {"game": root / "game", "backups_dir": root / "b2", "reverts_dir": root / "r2", "apply": True, "no_warp": True}
    rearrange.rename_room(campaign, "YARD", "COURT").apply()
    assert deploy.deploy_campaign(campaign, **kw)["rc"] == 0
    said = _said(capsys)
    assert "COLLISION" not in said and "COURT (YARD there)" in said
    assert dictionary_ids_at(root / "game" / AERIE)[6001] == ("FieldScene", "COURT")
    rearrange.rename_room(campaign, "COURT", "PLACE").apply()                # its own folder has it under a name as well
    shutil.rmtree(root / "b2")
    assert deploy.deploy_campaign(campaign, **kw)["rc"] == 0
    said = _said(capsys)
    assert "COLLISION" not in said and "PLACE (YARD there)" in said and "DROPS" not in said
    assert dictionary_ids_at(root / "game" / AERIE)[6001] == ("FieldScene", "PLACE")


@pytest.mark.parametrize("single", ["", None])
def test_another_room_on_one_of_its_ids_still_stops_it(zones, capsys, single):
    """...and the way out is other ids. That the folder may go is said for whoever has no use for it."""
    root = zones.parent
    assert _alone(root, SHARED, 6002, "ELSE", "ELSE")["rc"] == 0
    capsys.readouterr()
    for apply in (False, True):
        assert _journey(zones, single, apply=apply) == 2
        said = _said(capsys)
        assert "6002" in said and "`ff9mapkit reid`" in said.replace("(ff9mapkit reid)", "`ff9mapkit reid`")
        assert f"note: '{SHARED}' has " in said or apply                      # the rooms that are the same are no part of it
        assert [d.name for d in (root / "game").glob("FF9CustomMap*/")] == [SHARED]


@pytest.mark.parametrize("single", ["", None])
@pytest.mark.parametrize("theirs, fix", [
    ([(HUB_ID, "ELSE")], "give the hub another id, under [field] in HOME/HOME.field.toml."),
    ([(7001, "HOME")], "give the hub another name, under [field] in HOME/HOME.field.toml."),
    ([(HUB_ID, "ELSE"), (6002, "OTHER")], "give the hub another id, under [field] in HOME/HOME.field.toml, and give this "
                                          "journey's campaign other ids and names (`ff9mapkit reid`)."),
])
def test_what_is_the_hubs_own_is_changed_in_the_hubs_room(zones, capsys, single, theirs, fix):
    """...and moving a campaign, which was the only advice, would not have helped it."""
    game = zones.parent / "game"
    with (game / SHARED / "DictionaryPatch.txt").open("a", encoding="utf-8") as f:
        f.write("".join(_line(fid, name) + "\n" for fid, name in theirs))
    scripts = game / SHARED / "StreamingAssets/assets/resources/commonasset/eventengine/eventbinary/field/us"
    for _fid, name in theirs:
        (scripts / f"EVT_{name}.eb.bytes").write_bytes(b"\0")
    for apply in (False, True):
        assert _journey(zones, single, apply=apply) == 2
        said = _said(capsys)
        assert fix in said.replace("Give the hub", "give the hub") and "import-chain" not in said and "scratch/campaign" not in said


# ---------------------------------------------------------------- one room, alone, afterwards
@pytest.mark.parametrize("single, over", [("", HUB), (None, AERIE)])
def test_a_room_deployed_below_its_journey_says_that_it_does_not_show(zones, capsys, single, over):
    """...and that it goes there alone. "Deploy the whole journey again" was the only way for as long as an undo there
    took the room out of the game."""
    game = zones.parent / "game"
    assert _journey(zones, single) == 0
    _load(game, HUB, AERIE, VILLAGE, SHARED)
    capsys.readouterr()
    assert _alone(zones.parent, SHARED, 6000, "aerie/LIFT", "LIFT")["rc"] == 0
    out = capsys.readouterr().out
    assert (f"!! This change does not show: '{over}' has LIFT too and stands above '{SHARED}' in Memoria.ini, so the game "
            f"uses the copy in '{over}'. Deploy the room there as well: --id 6000 --name LIFT --mod-folder {over}") in out
    assert "COLLISION" not in out
    assert _alone(zones.parent, over, 6000, "aerie/LIFT", "LIFT")["rc"] == 0          # what it says to do
    out = capsys.readouterr().out
    assert "does not show" not in out and "COLLISION" not in out
    _load(game, SHARED, HUB, AERIE, VILLAGE)                                 # this copy shows: there is nothing to say
    assert _alone(zones.parent, SHARED, 6000, "aerie/LIFT", "LIFT")["rc"] == 0
    out = capsys.readouterr().out
    assert "LIFT too" not in out and "COLLISION" not in out


def test_a_room_in_a_folder_that_is_not_listed_yet(zones, capsys):
    """The other copy is somebody else's deploy: one from here moves with the room."""
    mine, game = "FF9CustomMap-mine", zones.parent / "game"
    assert _alone(zones.parent, mine, 6000, "aerie/LIFT", "LIFT", checkout="r2", no_mod_list=True)["rc"] == 0
    out = capsys.readouterr().out
    assert f"note: '{SHARED}' has LIFT too. The game uses the folder that stands higher" in out and "COLLISION" not in out
    assert "because you said --no-mod-list" in out and _listed(game) == [SHARED, "MoguriMain"]
    assert _alone(zones.parent, mine, 6000, "aerie/LIFT", "LIFT", checkout="r2")["rc"] == 0      # and by itself, it goes on
    out = capsys.readouterr().out
    assert f"{mine} is at the top of the game's mod list now" in out and "LIFT too" not in out and "by hand" not in out
    assert _listed(game) == [mine, SHARED, "MoguriMain"]


def test_a_higher_folder_with_only_the_room(zones, capsys):
    _load(zones.parent / "game", "FF9CustomMap-mine", SHARED)
    assert _alone(zones.parent, "FF9CustomMap-mine", 6000, "aerie/LIFT", "LIFT", checkout="r2")["rc"] == 0
    assert "LIFT too" not in capsys.readouterr().out
    assert _alone(zones.parent, SHARED, 6000, "aerie/LIFT", "LIFT")["rc"] == 0
    assert "Deploy the room there as well: --id 6000 --name LIFT --mod-folder FF9CustomMap-mine" in capsys.readouterr().out


# ---------------------------------------------------------------- one folder first, a folder for each campaign later
def _entry(game, folder, field):
    """New Game's entry in ``folder``, as ``--newgame`` writes it."""
    for p in newgame.override_paths(game / folder):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_opening(field))
    return {p.relative_to(game / folder).as_posix(): p.read_bytes() for p in newgame.override_paths(game / folder)}


def test_the_hubs_folder_lets_go_of_the_stories(zones, capsys):
    """It stands above the campaigns' folders: the scripts that the first deploy had left in it hid the new ones."""
    game = zones.parent / "game"
    assert _journey(zones) == 0
    entry = _entry(game, HUB, HUB_ID)
    _load(game, HUB, AERIE, VILLAGE, SHARED)
    capsys.readouterr()
    assert _journey(zones, None) == 0
    assert f"'{HUB}' had the whole journey in it from a one-folder deploy. It has only the hub now." in _said(capsys)
    assert eb_names_at(game / HUB) - {"evt_alex1_ts_opening"} == {"EVT_HOME"} and set(dictionary_ids_at(game / HUB)) == {HUB_ID}
    assert set(dictionary_ids_at(game / AERIE)) == {6000, 6001, 6002}
    assert entry.items() <= _files(game / HUB).items()                                   # New Game goes on to the hub
    capsys.readouterr()
    assert _journey(zones, None) == 0
    assert "one-folder deploy" not in _said(capsys)


# ---------------------------------------------------------------- New Game, when the deploy is told to leave it alone
@pytest.mark.parametrize("single, folder, field", [("", HUB, HUB_ID), ("", HUB, 6000), (None, HUB, HUB_ID),
                                                   (None, AERIE, 6000)])
def test_new_game_stays_where_it_was(zones, capsys, single, folder, field):
    """The second deploy replaced the folder with the entry in it, and closed with "New Game UNCHANGED"."""
    game = zones.parent / "game"
    assert _journey(zones, single) == 0
    entry = _entry(game, folder, field)
    _load(game, HUB, AERIE, VILLAGE, SHARED) if single is None else _load(game, HUB, SHARED)
    assert _journey(zones, single) == 0
    assert newgame.live_entry(game) == (folder, field) and entry.items() <= _files(game / folder).items()


def test_an_entry_to_a_room_that_is_gone_goes_with_it(zones, capsys):
    game = zones.parent / "game"
    assert _journey(zones) == 0
    _entry(game, HUB, 6100)
    zones.write_text(zones.read_text(encoding="utf-8").replace(ROWS, ROWS.split("\n\n")[0] + "\n"), encoding="utf-8")
    _load(game, HUB, "MoguriMain")
    for p in (game / SHARED).rglob("*"):
        if p.is_file():
            p.unlink()
    capsys.readouterr()
    assert _journey(zones) == 0                                                           # and a story less in the hub
    assert "!! New Game went to field 6100 until now, and does not any more: field 6100 is not deployed" in _said(capsys)
    assert newgame.live_entry(game) is None

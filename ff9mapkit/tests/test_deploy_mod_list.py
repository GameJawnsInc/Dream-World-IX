"""Every deploy of a room, a campaign, a journey or a battle switches its mod folder on in the game's list, and its undo
takes that back. (The list's own rules: test_modlist.py. This file is about the deploys that go by them.)

The installs and the undo scripts are real ones, in a made-up game folder; only the scripts of the rooms are stood in for."""
from __future__ import annotations

import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ff9mapkit import cli, coop, deploy, deployfield, modlist, provision
from ff9mapkit.battle import deploy as battle_deploy
from ff9mapkit.deploystack import dictionary_ids_at
from ff9mapkit.editor import installjob, jobs

from . import test_battle_deploy
from .test_home_hub import _room
from .test_hub_room_deploy import HUB, SHARED, _listed, _load, _project
from .test_journey_doors import _game

MINE, MOG = "FF9CustomMap-mine", "MoguriMain"


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A game with two mods in its list, two campaigns with their hub, and two rooms that belong to nothing."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    monkeypatch.delenv(modlist.AGAIN, raising=False)
    _project(tmp_path)
    for fid, name in ((7000, "ELSE"), (7001, "MORE")):
        _room(tmp_path, "", fid=fid, name=name, folder=name)
    _load(_game(tmp_path, monkeypatch), SHARED, MOG)
    monkeypatch.setenv("FF9_GAME_PATH", str(tmp_path / "game"))
    return tmp_path


def _ini(root) -> bytes:
    return (root / "game" / "Memoria.ini").read_bytes()


def _undo(script) -> str:
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                         env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert run.returncode == 0, run.stdout + run.stderr
    return run.stdout


def _alone(root, room="ELSE", fid=7000, folder=MINE, **kw):
    name = Path(room).name
    report = deployfield.deploy_field_at_id(root / room / f"{name}.field.toml", field_id=fid, name=name, mod_folder=folder,
                                            game=root / "game", backups_dir=root / "b", reverts_dir=root / "r", **kw)
    assert report["rc"] == 0
    return report["revert"]


def _kept(root) -> list:
    return sorted(p.name for p in (root / "b").glob("Memoria.ini*"))


# ---------------------------------------------------------------- one room, into a folder that others use too
def test_one_room_switches_its_folder_on_and_the_undo_switches_it_off(root, capsys):
    was = _ini(root)
    assert deployfield.plan_field_at_id(root / "ELSE/ELSE.field.toml", field_id=7000, name="ELSE", mod_folder=MINE,
                                        game=root / "game", reverts_dir=root / "r")["rc"] == 0
    assert f"{MINE} will be at the top of the game's mod list (it is not in it yet)." in capsys.readouterr().out
    assert _ini(root) == was                                                 # the dry run says it, and that is all

    undo = _alone(root)
    said = capsys.readouterr().out
    assert _listed(root / "game") == [MINE, SHARED, MOG] and len(_kept(root)) == 1
    assert f"{MINE} is at the top of the game's mod list now (it was not in it before)." in said and modlist.RESTART in said
    assert "the game's mod list is as it was before the deploy" in _undo(undo)
    assert _ini(root) == was and dictionary_ids_at(root / "game" / MINE) == {}


def test_a_redeploy_leaves_the_folder_where_the_player_put_it(root, capsys):
    """The deploy before it is undone first. The folder went with that, and came back at the top."""
    _alone(root)
    _load(root / "game", SHARED, MINE, MOG)
    moved = _ini(root)
    capsys.readouterr()
    undo = _alone(root)
    said = capsys.readouterr().out
    assert _ini(root) == moved and len(_kept(root)) == 1 and "mod list" not in said and modlist.RESTART not in said
    # ...and the first deploy's own undo is gone, so this one still knows that the folder came with it
    _undo(undo)
    assert _listed(root / "game") == [SHARED, MOG]


def test_the_folder_stays_while_another_room_is_in_it(root):
    first, second = _alone(root), _alone(root, "MORE", 7001)
    assert f"{MINE} stays in the game's mod list, because there is still something in it" in _undo(first)
    assert _listed(root / "game") == [MINE, SHARED, MOG]
    _undo(second)
    assert set(dictionary_ids_at(root / "game" / MINE)) == set()             # empty, and in the list: that hurts nobody


def test_a_deploy_into_a_folder_that_is_on_does_not_touch_the_file(root, capsys):
    was = _ini(root)
    undo = _alone(root, folder=SHARED)
    assert "mod list" not in capsys.readouterr().out and _kept(root) == []
    assert "_MOD_LIST" not in undo.read_text(encoding="utf-8")
    _undo(undo)
    assert _ini(root) == was


def test_one_room_in_a_folder_of_its_own(root, capsys):
    """``deploy`` without ``--id``."""
    was, kw = _ini(root), dict(game=root / "game", backups_dir=root / "b", reverts_dir=root / "r")
    folder = deploy.default_field_folder("ELSE")
    assert deploy.deploy_field(root / "ELSE/ELSE.field.toml", **kw)["rc"] == 0
    assert f"{folder} will be at the top of the game's mod list" in capsys.readouterr().out and _ini(root) == was
    report = deploy.deploy_field(root / "ELSE/ELSE.field.toml", apply=True, **kw)
    said = capsys.readouterr().out
    assert report["rc"] == 0 and _listed(root / "game") == [folder, SHARED, MOG]
    assert f"{folder} is at the top of the game's mod list now" in said and "FolderNames" not in said
    _undo(report["revert"])
    assert _ini(root) == was and not (root / "game" / folder).exists()


# ---------------------------------------------------------------- a campaign, a journey
def _campaign(root, **kw):
    shutil.rmtree(root / "b", ignore_errors=True)                            # a backup is named by the second
    report = deploy.deploy_campaign(root / "aerie/campaign.toml", game=root / "game", apply=True, backups_dir=root / "b",
                                    reverts_dir=root / "r", no_warp=True, **kw)
    assert report["rc"] == 0
    return report["revert"]


def test_a_campaign(root, capsys):
    folder = "FF9CustomMap-aerie"
    _campaign(root)
    said = capsys.readouterr().out
    assert _listed(root / "game") == [folder, SHARED, MOG]
    assert f"{folder} is at the top of the game's mod list now" in said and "1. RELAUNCH the game ONCE" in said
    _load(root / "game", SHARED, folder, MOG)
    moved = _ini(root)
    undo = _campaign(root)                                                   # again, over itself: it stays where it is
    assert _ini(root) == moved
    _undo(undo)                                                              # ...which leaves the first one, and its place
    assert _ini(root) == moved and set(dictionary_ids_at(root / "game" / folder)) == {6000, 6001, 6002}


def test_the_undo_of_a_campaign(root):
    was = _ini(root)
    _undo(_campaign(root))
    assert _ini(root) == was


@pytest.mark.parametrize("single, folders", [("", [HUB]), (None, [HUB, "FF9CustomMap-aerie", "FF9CustomMap-village"])])
def test_a_journey(root, capsys, single, folders):
    was = _ini(root)
    kw = dict(game=root / "game", single_folder=single, backups_dir=root / "b", reverts_dir=root / "r")
    assert deploy.deploy_journey(root / "journeys.toml", **kw)["rc"] == 0
    said = capsys.readouterr().out
    assert f"{folders[0]} will be at the top" in said or f"in this order: {folders[0]} (it is not in it yet)" in said
    assert _ini(root) == was
    report = deploy.deploy_journey(root / "journeys.toml", apply=True, **kw)
    assert report["rc"] == 0 and _listed(root / "game") == [*folders, SHARED, MOG]
    said = capsys.readouterr().out
    assert "=== 4. the game's mod list ===" in said and "1. RELAUNCH once" in said and "FolderNames = " not in said
    _undo(report["revert"])
    assert _ini(root) == was


def test_the_first_of_two_stories_deployed_by_itself_later_stays_below_the_hub(root):
    """The hub's menu is in the folder above. A campaign's own deploy must not put its folder on top of that."""
    assert deploy.deploy_journey(root / "journeys.toml", game=root / "game", apply=True, backups_dir=root / "b",
                                 reverts_dir=root / "r", single_folder=None)["rc"] == 0
    was = _ini(root)
    _campaign(root, allow_reflow=True)
    assert _ini(root) == was


# ---------------------------------------------------------------- a battle map
def test_a_battle_map(root, capsys, tmp_path):
    toml, game = test_battle_deploy._project(tmp_path), root / "game"
    was, kw = _ini(root), dict(mod_folder=MINE, game=game, backups_dir=root / "b", reverts_dir=root / "r")
    report = battle_deploy.deploy_battle(toml, **kw)
    said = capsys.readouterr().out
    assert report["relaunch"] and _listed(game) == [MINE, SHARED, MOG]
    assert f"{MINE} is at the top of the game's mod list now" in said and "Relaunch the game (it reads its mod list" in said
    first = report["revert"].read_text(encoding="utf-8")
    kw["backups_dir"] = root / "b2"                                          # a backup is named by the second
    battle_deploy.deploy_battle(toml, **kw)                                  # the folder is on by now: nothing to take back
    assert "_MOD_LIST" in first and "_MOD_LIST" not in report["revert"].read_text(encoding="utf-8")
    report["revert"].write_text(first, encoding="utf-8")
    _undo(report["revert"])
    assert _ini(root) == was


def test_a_picture_alone_needs_a_restart_only_for_the_list(root, capsys, tmp_path):
    """The game reads a battle map's own files when the battle starts."""
    toml = test_battle_deploy._project(tmp_path, '[battlemap]\nbbg = "BBG_B013"\n')
    for restart in (True, False):
        report = battle_deploy.deploy_battle(toml, mod_folder=MINE, game=root / "game", backups_dir=root / f"b{restart}",
                                             reverts_dir=root / "r")
        assert report["relaunch"] is restart and ("No relaunch needed" in capsys.readouterr().out) is not restart


# ---------------------------------------------------------------- the app's "Install to game"
def test_install_to_game_from_the_app(root, monkeypatch, capsys):
    was, mod = _ini(root), root / "game" / MINE

    def build(argv):
        mod.mkdir()
        (mod / "DictionaryPatch.txt").write_text("FieldScene 7000 11 ELSE ELSE 7000\n", encoding="utf-8")
        return build.code

    import ff9mapkit.cli
    monkeypatch.setattr(ff9mapkit.cli, "main", build)
    args = ["--mod", str(mod), "--backups", str(root / "b"), "--reverts", str(root / "r"), "--", "build", "F.toml"]
    build.code = 1                                                           # a build that failed: the list stays
    assert installjob.main(args) == 1 and _ini(root) == was
    _undo(jobs.latest_install_revert(root / "r"))
    build.code = 0
    capsys.readouterr()
    assert installjob.main(args) == 0 and _listed(root / "game") == [MINE, SHARED, MOG]
    said = capsys.readouterr().out
    assert f"{MINE} is at the top of the game's mod list now" in said and modlist.RESTART in said
    script = jobs.latest_install_revert(root / "r")
    assert jobs.install_revert_live(script) == str(mod)                      # the app still reads its own script
    _undo(script)
    assert _ini(root) == was and not mod.exists()


@pytest.mark.parametrize("named", ["FF9_MOD_FOLDER", ".ff9deploy.toml"])
def test_the_app_sends_a_room_where_its_deploy_will_show_it(root, monkeypatch, named):
    """The room is in the game already, from its story's folder. In a folder that somebody named it shows once that folder
    is at the top of the list, and there the deploy puts it: judged by the list as it was, the app named the story's."""
    story = "FF9CustomMap-aerie"
    _campaign(root)

    def goes_to(folder):
        return jobs.room_shown_from(folder, 6000, "LIFT", repo=root) or folder

    assert goes_to(SHARED) == story                                          # nobody named a folder: where the game has it
    if named == "FF9_MOD_FOLDER":
        monkeypatch.setenv(named, MINE)
    else:
        (root / named).write_text(f'mod_folder = "{MINE}"\n', encoding="utf-8")
    assert goes_to(MINE) == MINE
    _alone(root, "aerie/LIFT", 6000)
    assert _listed(root / "game")[:2] == [MINE, story] and goes_to(MINE) == MINE
    _load(root / "game", story, MINE, MOG)                                   # the player moved it below: there it stays
    assert goes_to(MINE) == story


# ---------------------------------------------------------------- told to keep out, and unable to
_ALL = {
    "one room": lambda root, **kw: _alone(root, **kw),
    "a room's own folder": lambda root, **kw: deploy.deploy_field(
        root / "ELSE/ELSE.field.toml", game=root / "game", apply=True, backups_dir=root / "b", reverts_dir=root / "r", **kw),
    "a campaign": lambda root, **kw: _campaign(root, **kw),
    "a journey": lambda root, **kw: deploy.deploy_journey(
        root / "journeys.toml", game=root / "game", apply=True, backups_dir=root / "b", reverts_dir=root / "r", **kw),
    "a journey in separate folders": lambda root, **kw: deploy.deploy_journey(
        root / "journeys.toml", game=root / "game", apply=True, single_folder=None, backups_dir=root / "b",
        reverts_dir=root / "r", **kw),
    "a battle": lambda root, **kw: battle_deploy.deploy_battle(
        test_battle_deploy._project(root), mod_folder=MINE, game=root / "game", backups_dir=root / "b",
        reverts_dir=root / "r", **kw),
}


@pytest.mark.parametrize("run", _ALL.values(), ids=_ALL)
def test_every_deploy_can_be_told_to_leave_the_list_alone(root, capsys, run):
    was = _ini(root)
    run(root, no_mod_list=True)
    said = capsys.readouterr().out
    assert _ini(root) == was and _kept(root) == []
    assert "because you said --no-mod-list" in said and said.count("at the top of the game's mod list") == 1
    assert "FolderNames = " in said and "Priorities = " in said


@pytest.mark.parametrize("run", _ALL.values(), ids=_ALL)
def test_a_list_that_cannot_be_changed_never_stops_a_deploy(root, capsys, run):
    """No Memoria.ini at all: the rooms are in, and the last lines say what is left to do."""
    (root / "game" / "Memoria.ini").unlink()
    run(root)
    said = capsys.readouterr().out
    assert "The deploy did not do it, because there is no Memoria.ini in the game folder." in said
    assert "MODS > Installed Mods" in said and any((root / "game").glob("FF9CustomMap-*"))


@pytest.mark.parametrize("module, deployer, line", [
    (deploy, "deploy_field", "deploy F.toml"), (deployfield, "plan_field_at_id", "deploy F.toml --id 7000"),
    (deployfield, "deploy_field_at_id", "deploy F.toml --id 7000 --apply"),
    (deploy, "deploy_campaign", "deploy-campaign c.toml"), (deploy, "deploy_journey", "deploy-journey j.toml"),
    (battle_deploy, "deploy_battle", "battle-deploy b.toml"),
    (deployfield, "deploy_field_at_id", "tools/deploy_field.py F.toml --id 7000"),
    (deploy, "deploy_campaign", "tools/deploy_campaign.py c.toml"),
    (deploy, "deploy_journey", "tools/deploy_journey.py j.toml"),
    (battle_deploy, "deploy_battle", "tools/deploy_battle.py b.toml"),
])
def test_the_flag_reaches_the_deploy(tmp_path, monkeypatch, module, deployer, line):
    """From the command line, and from the scripts of this repository (run as copies: they read the pin beside them)."""
    seen: list = []
    monkeypatch.setattr(module, deployer, lambda *a, **kw: seen.append(kw["no_mod_list"]) or {"rc": 0})
    monkeypatch.setattr(provision, "deploy_dirs", lambda: (tmp_path / "b", tmp_path / "r", None))
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setitem(sys.modules, "repo_root", SimpleNamespace(main_repo_root=lambda: tmp_path))
    for flag in ([], ["--no-mod-list"]):
        command, *rest = [*line.split(), *flag]
        if command.startswith("tools/"):
            (tmp_path / "tools").mkdir(exist_ok=True)
            script = shutil.copy(Path(__file__).resolve().parents[2] / command, tmp_path / "tools")
            monkeypatch.setattr(sys, "argv", [str(script), *rest])
            try:
                runpy.run_path(str(script), run_name="__main__")
            except SystemExit as e:
                assert not e.code
        else:
            assert cli.main([command, *rest]) == 0
    assert seen == [False, True]


def test_a_list_of_the_launchers_own_kind_is_read_as_it_is(root):
    """The one the owner has: names with a space after the comma, both lines, mods without a folder on this disk."""
    names = '"FF9CustomMap", "FF9CustomMap-world", "MoguriMain", "MoguriVideo", "FF9CustomMap-schema", "FF9CustomMap-msgs"'
    (root / "game/Memoria.ini").write_text(f"[Mod]\r\nFolderNames = {names}\r\nPriorities = {names}\r\n", encoding="utf-8",
                                           newline="")
    _alone(root)
    text = (root / "game/Memoria.ini").read_bytes().decode()
    assert text == f'[Mod]\r\nFolderNames = "{MINE}", {names}\r\nPriorities = "{MINE}", {names}\r\n'
    assert coop.read_folder_names(text)[1:] == [n.strip('"') for n in names.split(", ")]

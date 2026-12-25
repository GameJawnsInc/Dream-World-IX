"""The hub's room, deployed by itself (ff9mapkit.deploy.hub_room_alone).

A journey's deploy gives its hub a mod folder of its own, above the one that single rooms go into, and its menu counts on
the stories that the same deploy installed. A room deploy knew neither: a second copy landed in a folder that the game
never shows, and after a change to the list of stories the hub looked for the player's place in the wrong one.

The installs are real ones into a made-up game folder; only the scripts are stood in for."""
from __future__ import annotations

import re

import pytest

from ff9mapkit import config, coop, deploy, deployfield, journey, rearrange, savenumbers
from ff9mapkit.cli import main

from .test_home_hub import KEEPER, MENU, OLD_ROW, _own_hub, _room
from .test_journey_doors import _install
from .test_startcard import HUB_ID, ROWS, _aerie, _village

HUB, SHARED = "FF9CustomMap-home", "FF9CustomMap"


def _project(root, rows=ROWS):
    _aerie(root)
    _village(root)
    return _own_hub(root, rows, KEEPER.format("keeper", 400) + MENU)


def _swap(path):
    """The two stories change places in the file."""
    rows = "\n\n".join(reversed(ROWS.strip().split("\n\n"))) + "\n"
    path.write_text(path.read_text(encoding="utf-8").replace(ROWS, rows), encoding="utf-8")


def _load(game, *folders):
    """The game's mod list, in both lines, as the launcher writes them."""
    names = ", ".join(f'"{f}"' for f in folders)
    (game / "Memoria.ini").write_text(f"[Mod]\nFolderNames = {names}\nPriorities = {names}\n", encoding="utf-8")


def _listed(game) -> list:
    """Its folders, and that both lines say the same."""
    text = (game / "Memoria.ini").read_text(encoding="utf-8")
    on, every = coop.read_folder_names(text), coop._mod_names(coop.read_mod_line(text, "Priorities") or "")
    assert [f for f in every if f in on] == on
    return on


@pytest.fixture
def played(tmp_path, monkeypatch, capsys):
    """Two stories and their hub in the game, in the folders that Memoria.ini loads."""
    monkeypatch.delenv("FF9_MOD_FOLDER", raising=False)
    path = _project(tmp_path)
    assert _install(path, tmp_path, monkeypatch, None)[0] == 0
    _load(tmp_path / "game", HUB, "FF9CustomMap-aerie", "FF9CustomMap-village", SHARED)
    capsys.readouterr()
    return path


def _deploy(path, folder=HUB, *, fid=HUB_ID, room="HOME", name="HOME"):
    root = path.parent
    return deployfield.deploy_field_at_id(root / room / f"{room}.field.toml", field_id=fid, name=name, mod_folder=folder,
                                          game=root / "game", backups_dir=root / "b", reverts_dir=root / "r")


def _hub_of(path):
    return deploy.hub_in_game(path.parent / "game", journey.load_journeys(path))


def _files(folder) -> dict:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------- where the game has it
def test_the_hub_is_found_in_the_folder_that_the_game_loads(played):
    game = played.parent / "game"
    assert _hub_of(played) == HUB
    (game / SHARED).mkdir()
    (game / SHARED / "DictionaryPatch.txt").write_text(f"FieldScene {HUB_ID} 11 HOME HOME {HUB_ID}\n", encoding="utf-8")
    assert _hub_of(played) == HUB                                          # the higher of two is the one that shows
    _load(game, SHARED, HUB)
    assert _hub_of(played) == SHARED
    _load(game, "MoguriMain")
    assert _hub_of(played) == HUB                                          # installed, and not in Memoria.ini yet


def test_a_merged_journey_is_found_under_any_name(tmp_path, monkeypatch):
    path = _project(tmp_path)
    assert _install(path, tmp_path, monkeypatch, "MyStories")[0] == 0
    _load(tmp_path / "game", "FF9CustomMap-MyStories")
    assert _hub_of(path) == "FF9CustomMap-MyStories"


@pytest.mark.parametrize("line, found", [
    ("FieldScene {} 11 TEST TEST{} {}", HUB),                              # deployed by its id alone: the test name
    ("FieldScene {} 11 ELSE ELSE {}", None),                               # another mod's field with this id
    ("BattleScene {} HOME BBG_B001", None),
    ("", None),
])
def test_another_mods_field_is_not_the_hub(tmp_path, line, found):
    path = _project(tmp_path)
    folder = tmp_path / "game" / HUB
    folder.mkdir(parents=True)
    (folder / "DictionaryPatch.txt").write_text(line.format(*[HUB_ID] * 3) + "\n", encoding="utf-8")
    assert _hub_of(path) == found


def test_a_file_without_a_hub_has_none_in_the_game(tmp_path):
    _aerie(tmp_path)
    path = tmp_path / "journeys.toml"
    path.write_text('[[journey]]\ncampaigns = ["aerie"]\n', encoding="utf-8")
    assert deploy.hub_in_game(tmp_path, journey.load_journeys(path)) is None
    assert journey.hub_folder(journey.load_journeys(path), ()) is None


# ---------------------------------------------------------------- the deploy
def test_it_goes_where_the_hub_is_and_leaves_the_stories_alone(played, capsys):
    game = played.parent / "game"
    before = {d.name: _files(d) for d in game.glob("FF9CustomMap-*")}
    room = played.parent / "HOME" / "HOME.field.toml"
    room.write_text(room.read_text(encoding="utf-8").replace("pos = [400, -400]", "pos = [450, -400]"), encoding="utf-8")
    assert _deploy(played)["rc"] == 0
    said = capsys.readouterr()
    assert "warning" not in said.out and "COLLISION" not in said.out and said.err == ""
    after = {d.name: _files(d) for d in game.glob("FF9CustomMap-*")}
    assert after.keys() == before.keys()
    assert {n: f for n, f in after.items() if n != HUB} == {n: f for n, f in before.items() if n != HUB}
    assert [ln.split()[1:5:3] for ln in after[HUB]["DictionaryPatch.txt"].decode().splitlines()
            if ln.startswith("FieldScene")] == [[str(HUB_ID), "HOME"]]


def test_a_second_copy_is_said_with_the_folder_to_use(played, capsys):
    """The check of ids said it too, and its advice was to give the room another id."""
    assert _deploy(played, SHARED)["rc"] == 0
    out = capsys.readouterr().out
    assert (f"warning: the game has this hub in {HUB}, and this puts a second one into {SHARED}: only one of them shows. "
            f"Deploy it where it is: --mod-folder {HUB}") in out
    assert "ID COLLISION" not in out


def test_a_test_slot_is_no_second_copy(played, capsys):
    assert _deploy(played, SHARED, fid=30500, name=None)["rc"] == 0
    assert "warning" not in capsys.readouterr().out


def test_the_same_id_in_two_folders_is_still_said_of_other_rooms(played, capsys):
    """Only the hub's own room is excused from the general warning."""
    path = _room(played.parent, "", fid=6000, name="ELSE", folder="ELSE")
    assert _deploy(played, SHARED, fid=6000, room="ELSE", name="ELSE")["rc"] == 0, path
    assert "ID COLLISION" in capsys.readouterr().out


# ---------------------------------------------------------------- the stories it counts on
@pytest.mark.parametrize("folder", [HUB, SHARED])
def test_a_hub_that_counts_its_stories_otherwise_is_refused(played, capsys, folder):
    """The number of a story is its place in the file, in the hub and in the story's rooms."""
    _swap(played)
    game = played.parent / "game"
    before = {d.name: _files(d) for d in game.glob("FF9CustomMap*")}
    assert _deploy(played, folder)["rc"] == 2
    err = capsys.readouterr().err
    assert re.match(r"error: the game's copy of village and Highgale Heights is from before journeys.toml gave its stories "
                    r"these numbers, so this hub would look for the player's place in the wrong one\. To write the game's numbers "
                    r"into the file: ff9mapkit write-numbers (\S+journeys\.toml) --from game --apply\. To go on with the new ones, "
                    r"deploy the hub with its stories: ff9mapkit deploy-journey \1 --apply --reflow-flags\n", err)
    assert {d.name: _files(d) for d in game.glob("FF9CustomMap*")} == before
    savenumbers.write(played, deploy.copies_in(game)).apply()                             # the first of the two ways on
    assert _deploy(played, HUB)["rc"] == 0 and [j.save for j in journey.load_journeys(played).rows] == [2, 1]


@pytest.mark.parametrize("change, menu", [
    (lambda p: rearrange.rename_story(p, "aerie", "The Heights"), ["The Heights", "village"]),
    (lambda p: rearrange.order_stories(p, ["village", "aerie"]), ["village", "Highgale Heights"]),
    (lambda p: rearrange.take_out_story(p, "aerie"), ["village"]),
])
def test_another_name_or_order_needs_only_the_hub(played, capsys, change, menu):
    """The stories in the game keep their numbers, so the hub's room goes in alone (docs/JOURNEYS.md says so)."""
    change(played).apply()
    assert _deploy(played)["rc"] == 0
    said = capsys.readouterr()
    assert "warning" not in said.out and said.err == ""
    lines = next(p for p in sorted((played.parent / "game" / HUB).rglob("*.mes")) if "us" in p.parts).read_text(encoding="utf-8")
    first = re.findall(r"\[MOVE=18,0\]([^\n\[]+)", lines.partition("[ENDN]")[0])
    assert first == [row for name in menu for row in (name, f"{name} (finished)")] + ["Stay here, kupo..."]


def test_a_story_that_the_game_knows_from_before_it_was_one(played, capsys):
    """Its campaign was installed when no journeys.toml listed it: its rooms keep no place."""
    from ff9mapkit import stamp
    root = played.parent / "game" / "FF9CustomMap-village"
    old = stamp.read(root)
    assert {m.pop("story") for m in old["members"]} == {2}
    stamp.write(root, old)
    assert _deploy(played)["rc"] == 2
    err = capsys.readouterr().err
    assert "the game's copy of village is from before it was a story of journeys.toml" in err and err.endswith(" --apply\n")


def test_folders_that_the_game_does_not_load_have_no_say(played, capsys):
    """One folder per campaign once, one for all of them now: the old ones lie there and count for nothing."""
    from ff9mapkit import stamp
    game = played.parent / "game"
    old = stamp.read(game / "FF9CustomMap-village")
    for m in old["members"]:
        m["story"] = 7
    stamp.write(game / "FF9CustomMap-village", old)
    _load(game, HUB, "FF9CustomMap-aerie")
    assert _deploy(played)["rc"] == 0
    assert "warning: village is not in the game yet" in capsys.readouterr().out
    _load(game, "MoguriMain")                                              # not loaded yet, any of them: then they count
    assert _deploy(played)["rc"] == 2


def test_a_story_that_is_not_installed_yet_is_said(played, capsys):
    path = played
    path.write_text(path.read_text(encoding="utf-8") + OLD_ROW + OLD_ROW.replace("dali", "ice").replace("Dali", "Ice Cavern")
                    .replace("30840", "30850") + OLD_ROW.replace("dali", "real").replace("Dali", "The real Dali")
                    .replace("30840", "357"), encoding="utf-8")
    assert _deploy(path)["rc"] == 0
    out = capsys.readouterr().out
    assert ("warning: Dali and Ice Cavern are not in the game yet: picking one of them opens a black screen. Deploy the hub "
            "with its stories: ff9mapkit deploy-journey ") in out and "The real Dali" not in out


@pytest.mark.parametrize("n, says", [(1, "Dali is"), (2, "Dali and Ice are"), (4, "Dali, Ice, C and D are"),
                                     (6, "Dali, Ice, C and 3 more are")])
def test_a_long_list_of_absent_stories_is_cut(played, capsys, n, says):
    rows = [f'\n[[journey]]\nid = "s{k}"\nname = "{name}"\nentry = {30840 + k}\n'
            for k, name in enumerate(("Dali", "Ice", "C", "D", "E", "F")[:n])]
    played.write_text(played.read_text(encoding="utf-8") + "".join(rows), encoding="utf-8")
    assert _deploy(played)["rc"] == 0
    assert f"warning: {says} not in the game yet: picking " in capsys.readouterr().out


# ---------------------------------------------------------------- a folder of its own
@pytest.mark.parametrize("apply", [False, True])
def test_the_room_gets_no_folder_of_its_own(played, capsys, apply):
    """`ff9mapkit deploy` without --id. For a hub called HOME that is FF9CustomMap-HOME, replaced whole: on Windows the
    folder that a journey's deploy put the New Game entry into."""
    root = played.parent
    room = root / "HOME" / "HOME.field.toml"
    before = sorted(p.name for p in (root / "game").iterdir())
    argv = ["deploy", str(room), "--game", str(root / "game"), *(["--apply"] if apply else [])]
    assert main(argv) == 2
    assert capsys.readouterr().err == (
        f"HOME is the hub of journeys.toml, and the game has it in {HUB}, a folder with more than this room in it. To renew "
        f"only the room: ff9mapkit deploy {room} --id {HUB_ID} --name HOME --mod-folder {HUB} --apply\n")
    (root / "game" / HUB / "DictionaryPatch.txt").unlink()
    assert main(argv) == 2
    assert capsys.readouterr().err == (
        f"HOME is the hub of journeys.toml: its menu leads to other rooms. Deploy the hub with its stories: ff9mapkit "
        f"deploy-journey {played.resolve()} --apply\n")
    assert sorted(p.name for p in (root / "game").iterdir()) == before


# ---------------------------------------------------------------- the dry run, and any other room
def test_the_dry_run_says_it_first(played, capsys):
    root = played.parent
    argv = ["deploy", str(root / "HOME" / "HOME.field.toml"), "--id", str(HUB_ID), "--game", str(root / "game")]
    assert main([*argv, "--mod-folder", SHARED]) == 0
    assert f"  warn  [hub] the game has this hub in {HUB}" in capsys.readouterr().out
    assert main([*argv, "--mod-folder", HUB]) == 0
    assert "[hub]" not in capsys.readouterr().out
    _swap(played)
    assert main([*argv, "--mod-folder", HUB]) == 2
    assert "error: the game's copy of village and Highgale Heights is from before" in capsys.readouterr().err


def test_without_an_install_there_is_nothing_to_say(played, monkeypatch):
    def none(*_a):
        raise config.ConfigError("no install")
    monkeypatch.setattr(deploy, "find_game_path", none)
    assert deploy.hub_room_alone(played.parent / "HOME" / "HOME.field.toml", HUB_ID, SHARED) == deploy.HubAlone()


def test_a_room_that_is_no_hub_asks_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(deploy, "find_game_path", lambda *a: pytest.fail("asked for the install"))
    _project(tmp_path)
    assert deploy.hub_room_alone(tmp_path / "aerie" / "LIFT" / "LIFT.field.toml", 6000, SHARED) == deploy.HubAlone()

"""The game's list of mod folders (ff9mapkit.modlist): a deploy switches its folder on there, and its undo takes that back.

Until now every deploy ended with "put this folder into Memoria.ini", in two lines at once and with the launcher closed.
Nothing that was installed showed until somebody had done it.

The file is made up; the launcher is stood in for by what its source does when it starts."""
from __future__ import annotations

import os
import random
import subprocess
import sys

import pytest

from ff9mapkit import coop, deploystack, fsutil, modlist
from ff9mapkit.modlist import NEW, OFF, ON, ModList

HUB, SHARED, MOG, VIDEO = "FF9CustomMap-hub", "FF9CustomMap", "MoguriMain", "MoguriVideo"


# ---------------------------------------------------------------- what the tests stand on
def _line(names) -> str:
    return ", ".join(f'"{n}"' for n in names)


def _ini(game, names, order="same", *, rest="", newline="\n", encoding="utf-8"):
    """A game folder whose list is ``names``, with ``order`` for Priorities (None = no such line) and ``rest`` behind it."""
    order = names if order == "same" else order
    text = ("; made by a test\n[Mod]\n; the order counts\nFolderNames = " + _line(names) + "\n"
            + ("" if order is None else f"Priorities = {_line(order)}\n") + "UseFileList = 1\n[Graphics]\nFieldFPS = 60\n" + rest)
    game.mkdir(exist_ok=True)
    (game / "Memoria.ini").write_bytes(text.replace("\n", newline).encode(encoding))
    return game


def _now(game) -> ModList:
    text = (game / "Memoria.ini").read_text(encoding="utf-8-sig")
    order = coop.read_mod_line(text, "Priorities")
    return ModList(tuple(coop.read_folder_names(text)), None if order is None else tuple(coop._mod_names(order)))


def _launcher_starts(mods: ModList) -> ModList:
    """The list as the Memoria launcher leaves it when it starts (MainWindow_ModManager.cs: LoadModSettings reads
    Priorities and then FolderNames, UpdateModSettings writes both), for mods without options of their own."""
    every = coop._once([*(mods.order or ()), *mods.names])
    on = {n.lower() for n in mods.names}
    return ModList(tuple(n for n in every if n.lower() in on), tuple(every))


def _on(game, *folders, **kw):
    return modlist.switch_on(game, folders, backups_dir=game.parent / "b", stamp="T", **kw)


def _undo(game, change, **kw) -> list:
    said: list = []
    modlist.undo(game, modlist.record(change, game, **kw), out=said.append)
    return said


def _backups(game) -> list:
    return sorted(p.name for p in (game.parent / "b").glob("*"))


# ---------------------------------------------------------------- where a folder goes
def test_a_new_folder_goes_to_the_top_so_that_the_game_shows_it(tmp_path):
    game = _ini(tmp_path / "g", [SHARED, MOG], [SHARED, "Off", MOG])
    was = (game / "Memoria.ini").read_bytes()
    change = _on(game, HUB)
    assert _now(game) == ModList((HUB, SHARED, MOG), (HUB, SHARED, "Off", MOG)) == change.after
    assert change.changes and not change.problem and change.before.state(HUB) == NEW
    assert change.backup.read_bytes() == was and _backups(game) == ["Memoria.ini.preDEPLOY.T"]


def test_one_that_was_switched_off_comes_back_to_its_place(tmp_path):
    game = _ini(tmp_path / "g", [SHARED, MOG], [SHARED, "Off", HUB, MOG])
    assert _on(game, HUB).before.state(HUB) == OFF
    assert _now(game) == ModList((SHARED, HUB, MOG), (SHARED, "Off", HUB, MOG))
    game = _ini(tmp_path / "g", [SHARED, MOG], [SHARED, MOG, HUB])                       # with nothing behind it
    _on(game, HUB)
    assert _now(game) == ModList((SHARED, MOG, HUB), (SHARED, MOG, HUB))


@pytest.mark.parametrize("asked", [HUB, HUB.upper()])
def test_the_order_is_the_players(tmp_path, asked):
    """A folder that is on is left where it is, however its name is written, and the file is not touched."""
    game = _ini(tmp_path / "g", [MOG, HUB, SHARED])
    was = (game / "Memoria.ini").read_bytes()
    change = _on(game, asked)
    assert not change.changes and change.before.state(asked) == ON and change.folders == (HUB,)
    assert (game / "Memoria.ini").read_bytes() == was and _backups(game) == []
    assert modlist.record(change, game) is None and modlist.undo_code(None, game, "b") == ""


def test_the_folders_of_a_journey_go_to_the_top_in_their_order(tmp_path):
    a, b = "FF9CustomMap-a", "FF9CustomMap-b"
    want = (HUB, a, b, SHARED, MOG)
    for names, order in [([SHARED, MOG], "same"), ([b, SHARED, a, MOG], "same"), ([SHARED, MOG], [SHARED, b, MOG, HUB, a]),
                         ([HUB, a, b, SHARED, MOG], [SHARED, HUB, a, b, MOG])]:         # right now, not at the next start
        game = _ini(tmp_path / "g", names, order)
        change = _on(game, HUB, a, b, top=True)
        assert _now(game).names == want == _launcher_starts(_now(game)).names, (names, order)
        assert change.changes and [n for n in _now(game).order if n in want] == list(want)
        assert not _on(game, HUB, a, b, top=True).changes                                # and the next deploy finds it right


def test_the_options_of_a_mod_stay_with_it(tmp_path):
    """``Mod/Option`` is a folder inside a mod. The launcher switches it on with the mod and never lists it in Priorities."""
    game = _ini(tmp_path / "g", ["Alt", "Alt/Hard", MOG, HUB, HUB + "/Extra", SHARED], ["Alt", MOG, HUB, SHARED])
    _on(game, HUB, top=True)
    assert _now(game) == ModList((HUB, HUB + "/Extra", "Alt", "Alt/Hard", MOG, SHARED), (HUB, "Alt", MOG, SHARED))
    game = _ini(tmp_path / "g", ["Alt", "Alt/Hard", MOG], ["Alt", HUB, MOG])
    _on(game, HUB)
    assert _now(game) == ModList(("Alt", "Alt/Hard", HUB, MOG), ("Alt", HUB, MOG))


def test_whatever_it_writes_the_launcher_leaves_as_it_is():
    """Two hundred lists, each with mods that are on, mods that are off, and folders that only one line has. The launcher
    makes FolderNames out of Priorities: one line without the other holds until it is opened the next time."""
    rnd, all_ = random.Random(7), [f"M{i}" for i in range(9)]
    for _ in range(200):
        order = rnd.sample(all_, rnd.randint(0, 9))
        names = rnd.sample(all_, rnd.randint(0, 6))
        mods = ModList(tuple(names), rnd.choice([None, tuple(order)]))
        ours, top = rnd.sample(all_, rnd.randint(1, 3)), rnd.random() < 0.5
        after = modlist.switched(mods, ours, top=top)
        next_ = _launcher_starts(after)
        assert all(after.state(f) == ON == next_.state(f) for f in ours)
        others = [n for n in names if n not in ours]
        assert [n for n in after.names if n not in ours] == others                       # nobody else moves
        if top:
            assert list(after.names[:len(ours)]) == ours == list(next_.names[:len(ours)])
        else:
            assert [n for n in after.names if n in names] == names
        if after != mods:
            assert next_.names == after.names and (after.order is None or next_.order == after.order)
            assert modlist.switched(after, ours, top=top) == after


# ---------------------------------------------------------------- the file
@pytest.mark.parametrize("newline, encoding", [("\n", "utf-8"), ("\r\n", "utf-8"), ("\r\n", "utf-8-sig")])
def test_nothing_else_in_the_file_changes(tmp_path, newline, encoding):
    rest = "[Netsync]\nSessionCode = ff9-é漢\n; FolderNames = \"no\"\n"
    game = _ini(tmp_path / "g", [MOG], rest=rest, newline=newline, encoding=encoding)
    was = (game / "Memoria.ini").read_bytes()
    _on(game, HUB)
    said = f'"{HUB}", "{MOG}"'.encode()
    assert (game / "Memoria.ini").read_bytes() == was.replace(b'"MoguriMain"', said)


def test_a_name_with_a_comma_or_a_hash_is_one_name(tmp_path):
    """Between quotation marks everything is the name, for the game and for the launcher."""
    game = _ini(tmp_path / "g", ["Moguri, HD", "Mod #2"])
    _on(game, HUB)
    assert _now(game) == ModList((HUB, "Moguri, HD", "Mod #2"), (HUB, "Moguri, HD", "Mod #2"))


_ODD = {
    "no Memoria.ini": (None, "there is no Memoria.ini in the game folder"),
    "no section": ('FolderNames = "MoguriMain"\n', "Memoria.ini has no [Mod] section"),
    "two lines": ('[Mod]\nFolderNames = "A"\nFolderNames = "MoguriMain"\n', "has the line FolderNames more than once"),
    "no quotation marks": ("[Mod]\nFolderNames = MoguriMain\n", "the line FolderNames in Memoria.ini is not a plain list"),
    "a remark behind it": ('[Mod]\nFolderNames = "MoguriMain"\nPriorities = "MoguriMain" ; mine\n',
                           "the line Priorities in Memoria.ini is not a plain list"),
    "another encoding": (b'[Mod]\nFolderNames = "MoguriMain", "Caf\xe9"\n', "is not saved as UTF-8"),
}


@pytest.mark.parametrize("text, why", _ODD.values(), ids=_ODD)
def test_a_file_that_it_does_not_understand_is_left_alone(tmp_path, text, why):
    """...and the deploy ends with the steps by hand, as it always did. It has done its work by then."""
    game = tmp_path / "g"
    game.mkdir()
    if text is not None:
        (game / "Memoria.ini").write_bytes(text if isinstance(text, bytes) else text.encode())
    change = _on(game, HUB)
    assert why in change.problem and not change.changes and modlist.told(change) == []
    assert text is None or (game / "Memoria.ini").read_bytes() == (text if isinstance(text, bytes) else text.encode())
    said = "\n".join(modlist.by_hand(change))
    assert f"Put this folder at the top of the game's mod list, and leave the rest of the list as it is: {HUB}." in said
    assert why in said and "Tick it, select it and right-click the up arrow." in said
    have = '"MoguriMain"' if text is not None else '"<the mods you have in it now>"'
    assert f'FolderNames = "{HUB}", {have}' in said and "Priorities = " in said and "remove" not in said.lower()


def test_a_folder_that_is_on_needs_no_file_that_can_be_written(tmp_path):
    """There is nothing to do by hand either."""
    game = tmp_path / "g"
    game.mkdir()
    (game / "Memoria.ini").write_bytes(b'[Mod]\nFolderNames = "Caf\xe9", "' + HUB.encode() + b'"\n')
    change = _on(game, HUB)
    assert not change.problem and not change.changes and modlist.by_hand(change) == []


def test_told_to_keep_out_it_says_what_is_left_to_do(tmp_path):
    game = _ini(tmp_path / "g", [SHARED, MOG], [SHARED, "Off", MOG])
    was = (game / "Memoria.ini").read_bytes()
    change = _on(game, HUB, "FF9CustomMap-a", top=True, leave=True)
    assert (game / "Memoria.ini").read_bytes() == was and "--no-mod-list" in change.problem
    said = "\n".join(modlist.by_hand(change))
    assert f'FolderNames = "{HUB}", "FF9CustomMap-a", "{SHARED}", "{MOG}"\n' in said
    assert f'Priorities = "{HUB}", "FF9CustomMap-a", "{SHARED}", "Off", "{MOG}"' in said
    assert "these folders" in said and "in this order" in said and "the last one first" in said


@pytest.mark.parametrize("name", ['Some "Mod"', "a/b", "a;b", "Mod."])
def test_a_name_that_the_list_cannot_have(tmp_path, name):
    game = _ini(tmp_path / "g", [MOG])
    change = _on(game, name)
    assert "is no name that the game's mod list can have" in change.problem and _now(game).names == (MOG,)


def test_a_file_that_cannot_be_written_never_fails_a_deploy(tmp_path, monkeypatch):
    game = _ini(tmp_path / "g", [MOG])

    def refuses(*a, **k):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(fsutil, "atomic_write_text", refuses)
    change = _on(game, HUB)
    assert not change.changes and "Memoria.ini could not be changed (" in change.problem
    assert modlist.by_hand(change) and _now(game).names == (MOG,)


def test_two_deploys_at_once_do_not_lose_each_others_folder(tmp_path, monkeypatch):
    """The list is read again once the file is this deploy's alone."""
    game, locked = _ini(tmp_path / "g", [MOG]), fsutil.locked_sidecar

    def somebody_was_faster(path, *a, **k):
        monkeypatch.setattr(fsutil, "locked_sidecar", locked)
        _ini(game, ["Theirs", MOG])
        return locked(path, *a, **k)

    monkeypatch.setattr(fsutil, "locked_sidecar", somebody_was_faster)
    assert _on(game, HUB).before.names == ("Theirs", MOG)
    assert _now(game).names == (HUB, "Theirs", MOG)


# ---------------------------------------------------------------- what is said
def test_what_a_deploy_says(tmp_path):
    def said(names, order, *folders, done=True, top=False):
        game = _ini(tmp_path / "g", names, order)
        change = _on(game, *folders, top=top) if done else modlist.plan(game, folders, top=top)
        return modlist.told(change, done=done)[0]

    assert said([MOG], "same", HUB) == (
        f"Memoria.ini: {HUB} is at the top of the game's mod list now (it was not in it before).")
    assert said([MOG], "same", HUB, done=False) == (
        f"Memoria.ini: {HUB} will be at the top of the game's mod list (it is not in it yet).")
    assert said([SHARED, MOG], [SHARED, HUB, MOG], HUB) == (
        f"Memoria.ini: {HUB} is number 2 of 3 in the game's mod list now (it was switched off).")
    assert said([SHARED, HUB], "same", HUB) == (
        f"Memoria.ini is right as it is: {HUB} is number 2 of 2 in the game's mod list.")
    assert said([SHARED, HUB], "same", HUB, "A", top=True) == (
        f"Memoria.ini: these stand at the top of the game's mod list now, in this order: {HUB} (it was number 2), "
        f"A (it was not in it before).")
    assert "The line Priorities did not say the same" in said([HUB, MOG], [MOG, HUB], HUB, top=True)
    game = _ini(tmp_path / "g", [MOG])
    assert modlist.told(modlist.plan(game, [HUB], leave=True), done=False) == [
        "The game's mod list will stay as it is, because you said --no-mod-list. The deploy says at its end what to do by "
        "hand."]
    assert _now(game).names == (MOG,)                                                    # a plan touches nothing


def test_an_open_launcher_is_mentioned(tmp_path, monkeypatch):
    """It writes back the list that it read when it started."""
    monkeypatch.setattr(modlist, "launcher_open", lambda: True)
    game = _ini(tmp_path / "g", [MOG])
    change = _on(game, HUB)
    assert modlist.told(change)[-1] == "!! " + modlist.LAUNCHER_OPEN and _now(game).names == (HUB, MOG)
    assert modlist.LAUNCHER_OPEN in _undo(game, change)[-1]


# ---------------------------------------------------------------- the undo
@pytest.mark.parametrize("names, order, folders, top", [
    ([SHARED, MOG], [SHARED, "Off", MOG], [HUB], False), ([SHARED, MOG], [SHARED, HUB, MOG], [HUB], False),
    ([SHARED, MOG], None, [HUB], False), ([SHARED, HUB, MOG], [SHARED, HUB, "Off", MOG], [HUB, "A"], True),
])
def test_the_undo_puts_the_whole_list_back(tmp_path, names, order, folders, top):
    game = _ini(tmp_path / "g", names, order)
    was = (game / "Memoria.ini").read_bytes()
    change = _on(game, *folders, top=top)
    assert (game / "Memoria.ini").read_bytes() != was
    assert _undo(game, change) == ["  Memoria.ini: the game's mod list is as it was before the deploy."]
    assert (game / "Memoria.ini").read_bytes() == was
    assert _undo(game, change) == []                                                     # a second time: nothing to do


def test_the_undo_leaves_what_the_player_changed_since(tmp_path):
    game = _ini(tmp_path / "g", [SHARED, "Off", MOG], [SHARED, "Off", MOG])
    new, off = _on(game, HUB), None
    _ini(game, [MOG, HUB, SHARED], [MOG, HUB, "Off", SHARED])                            # moved two, switched one off
    assert _undo(game, new) == [f"  Memoria.ini: {HUB} is out of the game's mod list again."]
    assert _now(game) == ModList((MOG, SHARED), (MOG, "Off", SHARED))

    game = _ini(tmp_path / "g", [SHARED, MOG], [SHARED, HUB, MOG])
    off = _on(game, HUB)
    _ini(game, [MOG, SHARED, HUB])
    _undo(game, off)
    assert _now(game) == ModList((MOG, SHARED), (MOG, SHARED, HUB))                      # off again, and still installed

    game = _ini(tmp_path / "g", [SHARED, HUB, MOG])
    moved = _on(game, HUB, top=True)
    _ini(game, [HUB, MOG, SHARED])
    assert _undo(game, moved) == [] and _now(game).names == (HUB, MOG, SHARED)           # it was on before: it stays on


def _patch(game, folder, *lines):
    (game / folder).mkdir(exist_ok=True)
    (game / folder / "DictionaryPatch.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_a_shared_folder_stays_while_something_of_somebody_elses_is_in_it(tmp_path):
    ours, theirs = "FieldScene 6000 11 LIFT LIFT 6000", "FieldScene 6001 11 YARD YARD 6001"
    game = _ini(tmp_path / "g", [MOG])
    _patch(game, HUB, ours)
    change = _on(game, HUB)
    rec = modlist.record(change, game, shared=True, fresh=True)
    said: list = []
    _patch(game, HUB, theirs)                                                            # ours is gone, theirs came
    modlist.undo(game, rec, out=said.append)
    assert _now(game).names == (HUB, MOG)
    assert said == [f"  Memoria.ini: {HUB} stays in the game's mod list, because there is still something in it."]
    _patch(game, HUB)
    (game / HUB / "Battle.fbx").write_bytes(b"1")                                        # a file without a line of its own
    modlist.undo(game, rec, out=said.append)
    assert _now(game).names == (HUB, MOG)
    (game / HUB / "Battle.fbx").unlink()
    modlist.undo(game, rec, out=said.append)
    assert _now(game).names == (MOG,)


def test_what_was_in_the_folder_before_does_not_hold_it(tmp_path):
    """It was off with that in it: nobody has put it on since."""
    game = _ini(tmp_path / "g", [MOG], [HUB, MOG])
    _patch(game, HUB, "FieldScene 6001 11 YARD YARD 6001")
    change = _on(game, HUB)
    modlist.undo(game, modlist.record(change, game, shared=True, fresh=modlist.nothing_in(game / HUB)), out=lambda *_: None)
    assert _now(game) == ModList((MOG,), (HUB, MOG))


@pytest.mark.parametrize("name, text, nothing", [
    ("ModDescription.xml", "<Mod/>", True), ("ModFileList.txt", "a.png", True), (".ff9build.json", "{}", True),
    ("DictionaryPatch.txt", "\n// none\n# none\n", True), ("DictionaryPatch.txt.lock", "", True),
    ("DictionaryPatch.txt", "FieldScene 1 2 A A 1\n", False), ("ShopItems.csv", "", False),
    ("StreamingAssets/data/notes.txt", "", False),
])
def test_when_a_folder_has_nothing_in_it(tmp_path, name, text, nothing):
    assert modlist.nothing_in(tmp_path / "none") is True                                 # and one that is not there
    p = tmp_path / "m" / name
    p.parent.mkdir(parents=True)
    p.write_text(text, encoding="utf-8")
    assert modlist.nothing_in(tmp_path / "m") is nothing


def test_the_undo_that_a_redeploy_runs_first_leaves_the_list(tmp_path, monkeypatch):
    """The room is out for a moment only. Its folder left the list too, and came back at the top each time."""
    game = _ini(tmp_path / "g", [SHARED, MOG])
    change = _on(game, HUB)
    _ini(game, [SHARED, HUB, MOG])
    monkeypatch.setenv(modlist.AGAIN, HUB.lower())
    assert _undo(game, change) == [] and _now(game).names == (SHARED, HUB, MOG)
    monkeypatch.setenv(modlist.AGAIN, SHARED)                                            # another folder's deploy
    _undo(game, change)
    assert _now(game).names == (SHARED, MOG)


def test_an_undo_never_raises_and_says_what_is_left(tmp_path):
    game = _ini(tmp_path / "g", [MOG])
    change = _on(game, HUB)
    (game / "Memoria.ini").write_text(f"[Mod]\nFolderNames = {HUB}, {MOG}\n", encoding="utf-8")
    (said,) = _undo(game, change)
    assert f"!! {HUB} is still in the game's mod list (" in said and "MODS > Installed Mods" in said
    (game / "Memoria.ini").unlink()
    assert _undo(game, change) == []                                                     # no list: nothing in it


def test_the_generated_undo_runs_by_itself(tmp_path):
    """As a file, in a process of its own, with nothing but the paths that the deploy wrote into it."""
    game = _ini(tmp_path / "The Game's", [SHARED, MOG])
    was = (game / "Memoria.ini").read_bytes()
    change = _on(game, HUB)
    code = modlist.undo_code(modlist.record(change, game), game, tmp_path / "b")
    script = tmp_path / "revert.py"
    script.write_text('"""An undo."""\nprint("the rooms are out")\n' + code, encoding="utf-8")
    assert modlist.record_in(script, HUB.upper())["was"] == {HUB: NEW} and modlist.record_in(script, SHARED) is None
    assert modlist.record_in(tmp_path / "none.py", HUB) is None
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", modlist.AGAIN)}
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, cwd=tmp_path, env=env)
    assert run.returncode == 0 and run.stderr == "", run.stderr
    assert "the rooms are out" in run.stdout and "is as it was before the deploy" in run.stdout
    assert (game / "Memoria.ini").read_bytes() == was
    assert any(n.startswith("Memoria.ini.preREVERT") for n in _backups(game))


def test_a_generated_undo_without_its_kit_says_what_to_do(tmp_path):
    game = _ini(tmp_path / "g", [MOG])
    code = modlist.undo_code(modlist.record(_on(game, HUB), game), game, tmp_path / "b")
    kit = str(tmp_path / "gone")
    script = tmp_path / "revert.py"
    script.write_text(code.replace(repr(str(deploystack.__file__).rsplit(os.sep, 2)[0]), repr(kit)), encoding="utf-8")
    run = subprocess.run([sys.executable, "-S", str(script)], capture_output=True, text=True, cwd=tmp_path,
                         env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    assert run.returncode == 0, run.stderr
    assert "!! The game's mod list was not changed back" in run.stdout and f"take the tick of {HUB} away" in run.stdout
